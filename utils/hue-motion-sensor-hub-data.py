#!/usr/bin/env python3
"""Read selected Hue motion sensor data for Home Assistant.

Purpose:
    Read sensitivity and device attributes for the selected Hue motion sensor.

Behavior:
    Read live IP/username helpers over Core's local API Unix socket, GET the
    Hue v1 sensors endpoint, and select by exact device name. Preserve bridge
    certificate compatibility with curl --insecure, only for the Hue request.

Compatibility:
    Python 3.9+ standard library in Supervisor-managed Home Assistant Core
    with the Supervisor Core API Unix socket.

Usage / inputs:
    python3 /config/utils/hue-motion-sensor-hub-data.py --device-name-b64 NAME
    NAME is the non-secret UTF-8 device name encoded with HA's base64_encode.
    SUPERVISOR_CORE_API_SOCKET supplies the socket path; no token is needed.
    Read input_text.hue_hub_ip and input_text.hue_hub_username on each invocation.
    --help and --version do not access files or the network.

Outputs / side effects:
    Compact JSON per match; empty stdout for no match or bridge transport failure,
    as with curl piped into jq without pipefail. Invalid data/local API failures
    exit nonzero with a sanitized error. Duplicate matches remain multiple JSON
    lines, which HA cannot interpret as one sensor object. No writes or API
    mutations. Credentials, URLs, and response bodies are never logged.

Prerequisites:
    Run inside Core, with access to its configured Unix socket and Hue bridge.

Author:
    Torsten Juul-Jensen.

Version:
    1.0.0

Changelog:
    1.0.0: Extract the Hue sensor pipeline without credential-bearing arguments.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import http.client
import json
import os
from pathlib import PurePosixPath
import socket
import ssl
import sys
from typing import Any
from urllib.parse import quote


VERSION = "1.0.0"
CORE_TIMEOUT = 2
BRIDGE_TIMEOUT = 10


class ReaderError(Exception):
    """A safe error message, never containing input values or response bodies."""


class CoreConnection(http.client.HTTPConnection):
    """HTTP over the existing privileged local Core API socket."""

    def __init__(self, socket_path: str) -> None:
        super().__init__("localhost", timeout=CORE_TIMEOUT)
        self.socket_path = socket_path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(self.socket_path)
        except OSError:
            sock.close()
            raise
        self.sock = sock


def read_helper(entity_id: str) -> str:
    """Read one live helper without a stored token or a restore-state snapshot."""
    socket_path = os.environ.get("SUPERVISOR_CORE_API_SOCKET", "")
    if not socket_path or not PurePosixPath(socket_path).is_absolute():
        raise ReaderError("Core API Unix socket is not configured")
    connection = CoreConnection(socket_path)
    try:
        connection.request("GET", f"/api/states/{entity_id}",
                           headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise ReaderError("Unable to read live Hue helpers")
        payload = json.loads(response.read())
        if not isinstance(payload, dict) or not isinstance(payload.get("state"), str):
            raise ReaderError("Invalid live Hue helper response")
        return payload["state"]
    except (OSError, http.client.HTTPException, ValueError):
        raise ReaderError("Unable to read live Hue helpers") from None
    finally:
        connection.close()


def fetch_sensors(host: str, username: str) -> bytes:
    """Fetch the same v1 endpoint; do not redirect credential-bearing requests."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    connection = http.client.HTTPSConnection(host, timeout=BRIDGE_TIMEOUT, context=context)
    try:
        connection.request("GET", f"/api/{quote(username, safe='')}/sensors/",
                           headers={"Accept": "application/json"})
        # curl without --fail also passes HTTP error bodies to jq.
        try:
            return connection.getresponse().read()
        except http.client.IncompleteRead as error:
            # curl can emit a partial body before failing; jq still parses it.
            return error.partial
    finally:
        connection.close()


def select_sensors(raw: bytes, device_name: str) -> list[dict[str, Any]]:
    """Apply the existing jq object merge, including null config fields."""
    if not raw.strip():
        return []
    try:
        sensors = json.loads(raw)
    except ValueError:
        raise ReaderError("Invalid Hue sensor JSON") from None
    if isinstance(sensors, dict):
        entries = sensors.items()
    elif isinstance(sensors, list):
        entries = enumerate(sensors)
    else:
        raise ReaderError("Unexpected Hue sensor response")
    matches = []
    for device_id, device in entries:
        if device is None:
            continue
        if not isinstance(device, dict):
            raise ReaderError("Unexpected Hue sensor entry")
        if device.get("name") != device_name:
            continue
        config = device.get("config")
        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise ReaderError("Unexpected Hue sensor config")
        matches.append({"device_id": device_id, **device,
                        "sensitivity": config.get("sensitivity"),
                        "sensitivitymax": config.get("sensitivitymax"),
                        "on": config.get("on")})
    return matches


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--device-name-b64", required=True,
                        help="Non-secret UTF-8 device name encoded as base64")
    args = parser.parse_args(argv)
    try:
        try:
            device_name = base64.b64decode(args.device_name_b64, validate=True).decode("utf-8")
        except (ValueError, binascii.Error):
            raise ReaderError("Invalid encoded device name") from None
        host = read_helper("input_text.hue_hub_ip")
        username = read_helper("input_text.hue_hub_username")
        try:
            raw = fetch_sensors(host, username)
        except (OSError, http.client.HTTPException, ValueError):
            print("Unable to fetch Hue sensor data", file=sys.stderr)
            return 0
        matches = select_sensors(raw, device_name)
    except ReaderError as error:
        print(str(error), file=sys.stderr)
        return 1
    for match in matches:
        print(json.dumps(match, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
