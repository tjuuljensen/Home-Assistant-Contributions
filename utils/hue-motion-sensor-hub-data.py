#!/usr/bin/env python3
"""Read or change Hue motion sensitivity and register a local bridge.

Usage: python3 /config/utils/hue-motion-sensor-hub-data.py --help
Inputs: base64 JSON with one sensor for read/set or Hue Bridge candidates for registration.
Use --diagnose for an anonymous GET-only summary of all registered bridges.
Outputs: JSON sensor data or public bridge labels. Diagnostics omit credentials.
Registration creates a Hue user and saves a private file in /config/data.
Name refresh, local aliases and confirmed removal update only that file.
Only --set changes a sensor, using the Hue v1 API and a fresh Zigbee ID match.
Requires Python 3.9+, a writable configuration directory and a local Hue Bridge.
Author: Torsten Juul-Jensen
Version: 2.3.4
Changelog:
    2.3.4: Forget one confirmed local registration, even when its bridge is offline.
    2.3.3: Allow a bridge's own Hue Hub or Hue Bridge number as a display name.
    2.3.2: Refresh Hue names and save local aliases without pairing again.
    2.3.1: Display Hue Bridge names while preserving saved registrations and renewal aliases.
    2.3.0: Allocate numbered hub names dynamically and renew any saved hub by name.
    2.2.0: Identify hubs by IP and Hue Bridge ID. Require explicit renewal to replace a key.
    2.1.0: Add a read-only compatibility report for registered bridges.
    2.0.0: Store credentials privately, pin certificates and verify writes.
    1.0.0: Extract the Hue sensor reader from the shell pipeline.
"""

from __future__ import annotations

import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
from ipaddress import IPv4Address, IPv4Network
import json
import os
from pathlib import Path
import re
import ssl
import sys
import tempfile
from urllib.parse import quote


VERSION = "2.3.4"
ZIGBEE_ADDRESS = r"(?:[a-fA-F0-9]{2}:){7}[a-fA-F0-9]{2}"
REGISTRY = Path("/config/data/hue-motion-sensitivity.json")
LEVELS = {
    2: ("Low", "Medium", "High"),
    4: ("Very low", "Low", "Medium", "High", "Very high"),
}
LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class BridgeError(Exception):
    """A message safe to display in Home Assistant."""


def parse_target(encoded: str) -> dict:
    try:
        target = json.loads(base64.b64decode(encoded, validate=True))
        if (isinstance(target, dict)
                and re.fullmatch(r"binary_sensor\.[a-z0-9_]+", str(target.get("entity")))
                and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", str(target.get("entry") or ""))
                and re.fullmatch(ZIGBEE_ADDRESS, str(target.get("mac")))):
            return target
    except ValueError:
        pass
    raise BridgeError("Select an available Hue motion sensor with a Zigbee address.")


def local_ip(value: str) -> str:
    try:
        address = IPv4Address(value)
        if any(address in network for network in LAN):
            return str(address)
    except ValueError:
        pass
    raise BridgeError("Enter the private IPv4 address of the Hue Bridge.")


def load_bridges() -> dict:
    try:
        bridges = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if isinstance(bridges, dict) and all(
        isinstance(row, dict) and all(isinstance(row.get(key), str) and row[key]
                                      for key in ("name", "ip", "user", "pin"))
        and re.fullmatch(r"Hue Hub [1-9][0-9]*", row["name"])
        and re.fullmatch(r"[a-f0-9]{64}", row["pin"])
        and all(key not in row or (row[key] and row[key] == valid_name(row[key]))
                for key in ("alias", "hue_name"))
        and ("alias" not in row or fits_registration(row["alias"], row["name"]))
        for row in bridges.values()
    ) and len({row["name"] for row in bridges.values()}) == len(bridges):
        return bridges
    raise BridgeError("Check the private Hue Bridge file.")


def save_bridges(bridges: dict) -> None:
    REGISTRY.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # A same-directory temporary file keeps the previous registration intact
    # until the complete replacement is ready. mkstemp uses mode 0600 on Linux.
    fd, filename = tempfile.mkstemp(dir=REGISTRY.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(bridges, handle)
        os.replace(filename, REGISTRY)
    finally:
        Path(filename).unlink(missing_ok=True)


def commit_bridges(previous: dict, updated: dict) -> None:
    """Serialize the final compare and replace across HA shell commands on Linux."""
    directory = None
    try:
        if os.name == "posix" and updated != previous:
            import fcntl

            REGISTRY.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            directory = os.open(REGISTRY.parent, os.O_RDONLY)
            fcntl.flock(directory, fcntl.LOCK_EX)
        if load_bridges() != previous:
            raise BridgeError("Registrations changed. Refresh and retry.")
        if updated != previous:
            save_bridges(updated)
    finally:
        if directory is not None:
            os.close(directory)


def bridge_label(name: str) -> str:
    """Keep the original on-disk names readable by earlier package versions."""
    return name.replace("Hue Hub ", "Hue Bridge ", 1)


def fits_registration(name: str, saved: str) -> bool:
    """Both numbered spellings belong to the same permanent registration."""
    if not re.fullmatch(r"hue (hub|bridge) [0-9]+", name, re.I):
        return True
    return name.casefold() in {saved.casefold(), bridge_label(saved).casefold()}


def valid_name(value: object) -> str:
    """Normalize display text and exclude Home Assistant placeholders."""
    if not isinstance(value, str) or not value.isprintable():
        return ""
    name = " ".join(value.split())
    if not 1 <= len(name) <= 64 or name.casefold() in {"unknown", "unavailable", "undefined"}:
        return ""
    return name


def display_names(bridges: dict) -> dict:
    """Aliases take priority. Ambiguous automatic names fall back to stable numbers."""
    aliases = {key: row["alias"] for key, row in bridges.items() if row.get("alias")}
    preferred = {}
    for key, row in bridges.items():
        name = aliases.get(key) or row.get("hue_name", "")
        preferred[key] = name if fits_registration(name, row["name"]) else ""
    counts = Counter(name.casefold() for name in preferred.values())
    return {key: name if name and (key in aliases or counts[name.casefold()] == 1)
            else bridge_label(bridges[key]["name"]) for key, name in preferred.items()}


def public_bridges(bridges: dict) -> list:
    labels = display_names(bridges)
    result = []
    for key, row in bridges.items():
        item = {"name": labels[key], "ip": row["ip"], "entry": key}
        if row.get("alias") or labels[key] != bridge_label(row["name"]):
            item.update(number=bridge_label(row["name"]), custom=bool(row.get("alias")))
        result.append(item)
    return result


def read_bridge_name(row: dict) -> str:
    """Older registrations have a pinned certificate but no saved bridge ID."""
    try:
        config = request(row, "GET", "/config")
        if not isinstance(config, dict):
            return ""
        if "bridge_id" in row and str(config.get("bridgeid")).lower() != row["bridge_id"]:
            return ""
        return valid_name(config.get("name"))
    except (BridgeError, OSError, ValueError, http.client.HTTPException):
        return ""


def update_names(bridges: dict, edit: str | None = None) -> dict:
    """Refresh all names, or edit the selected registration with a stale-selection guard."""
    before = display_names(bridges)
    updated = {key: row.copy() for key, row in bridges.items()}
    refresh = list(updated)
    if edit is not None:
        try:
            target = json.loads(base64.b64decode(edit, validate=True))
        except ValueError:
            target = None
        if not isinstance(target, dict):
            raise BridgeError("Invalid name request. Refresh and retry.")
        matches = [key for key, row in bridges.items()
                   if before[key] == target.get("name") and row["ip"] == target.get("ip")]
        if len(matches) != 1:
            raise BridgeError("Select a saved bridge and leave its recalled IP unchanged.")
        key = matches[0]
        if target.get("use_hue") is True:
            updated[key].pop("alias", None)
            refresh = [key]
        else:
            alias = valid_name(target.get("alias"))
            if not alias:
                raise BridgeError("Enter a valid local name of up to 64 characters.")
            saved = bridges[key]["name"]
            if not fits_registration(alias, saved):
                raise BridgeError(f"For a numbered name, use {bridge_label(saved)} or {saved} for this bridge.")
            if any(alias.casefold() in {before[k].casefold(), row.get("hue_name", "").casefold()}
                   for k, row in bridges.items() if k != key):
                raise BridgeError("Another bridge already uses that name. Choose a different name.")
            updated[key]["alias"] = alias
            refresh = []

    failed = 0
    if refresh:
        with ThreadPoolExecutor(max_workers=8) as pool:
            names = pool.map(read_bridge_name, (bridges[k] for k in refresh))
            for key, name in zip(refresh, names):
                if name:
                    updated[key]["hue_name"] = name
                else:
                    failed += 1
    commit_bridges(bridges, updated)
    return bridge_result(before, updated, failed)


def bridge_result(before: dict, updated: dict, failed: int = 0) -> dict:
    """Let the dashboard follow a surviving bridge even if its display label changed."""
    rows = public_bridges(updated)
    for row in rows:
        row["previous_name"] = before[row["entry"]]
    return {"bridges": rows, "failed": failed}


def remove_bridge(bridges: dict, encoded: str) -> dict:
    """Forget exactly one local registration. Never contact or revoke access on Hue."""
    try:
        target = json.loads(base64.b64decode(encoded, validate=True))
    except ValueError:
        target = None
    if not isinstance(target, dict) or target.get("confirm") is not True:
        raise BridgeError("Confirm local removal with confirm: true.")
    before = display_names(bridges)
    label = target.get("bridge")
    if label == "selected":
        matches = [key for key, name in before.items() if name == target.get("name")]
        if len(matches) != 1 or bridges[matches[0]]["ip"] != target.get("ip"):
            raise BridgeError("Select a saved bridge and leave its recalled IP unchanged.")
    else:
        matches = [key for key, row in bridges.items()
                   if label in (row["name"], bridge_label(row["name"]))]
        if len(matches) != 1:
            raise BridgeError("Specify a saved bridge by permanent number, for example Hue Bridge 2.")
    updated = bridges.copy()
    removed = updated.pop(matches[0])
    commit_bridges(bridges, updated)
    return {**bridge_result(before, updated), "removed": bridge_label(removed["name"])}


def request(bridge: dict, method: str, suffix: str, payload: dict | None = None):
    """Trust first use only during pairing. Check the same socket before sending a key."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    connection = http.client.HTTPSConnection(local_ip(bridge["ip"]), timeout=4, context=context)
    try:
        connection.connect()
        pin = hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest()
        if method == "GET" and suffix == "/config" and "user" not in bridge:
            # First contact during setup. Bind the later POST and verification to this certificate.
            bridge["pin"] = pin
            path = "/api/config"
        else:
            if pin != bridge["pin"]:
                raise BridgeError("Bridge certificate changed. Verify the IP before renewing access.")
            path = "/api/" if method == "POST" else "/api/" + quote(bridge["user"], safe="") + suffix
        body = json.dumps(payload) if payload is not None else None
        connection.request(method, path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise BridgeError("Bridge rejected the request. Check registration.")
        return json.loads(response.read())
    finally:
        connection.close()


def motion_address(device: dict) -> str:
    return str(device.get("uniqueid", "")).split("-", 1)[0].lower()


def sensor_problem(device: dict) -> str | None:
    config = device.get("config")
    if not isinstance(config, dict):
        return "missing_config"
    if config.get("reachable") is False:
        return "offline"
    maximum, value = config.get("sensitivitymax"), config.get("sensitivity")
    if (type(maximum) is not int or maximum not in LEVELS
            or type(value) is not int or not 0 <= value <= maximum):
        return "unsupported_range"
    return None


def read_sensor(bridge: dict, target: dict) -> dict:
    sensors = request(bridge, "GET", "/sensors/")
    if not isinstance(sensors, dict):
        raise BridgeError("Unable to read sensors. Check bridge registration.")
    key, device = matching_sensor(sensors, target["mac"])
    config = device["config"]
    maximum, value = config["sensitivitymax"], config["sensitivity"]
    info = {field: device.get(field) for field in ("name", "productname", "modelid", "swversion", "state")}
    return {**info, "config": config, "device_id": key, "source_entity": target["entity"],
            "sensitivity": value, "sensitivitymax": maximum,
            "level": LEVELS[maximum][value], "levels": LEVELS[maximum], "on": config.get("on")}


def matching_sensor(sensors: dict, address: str) -> tuple[str, dict]:
    # Temperature and light resources share the physical sensor's Zigbee address.
    matches = [
        (key, device) for key, device in sensors.items()
        if isinstance(device, dict) and device.get("type") == "ZLLPresence"
        and motion_address(device) == address.lower()
    ]
    if len(matches) != 1 or not re.fullmatch(r"[0-9]+", matches[0][0]):
        raise BridgeError("Expected one matching motion sensor. Check the bridge and sensor.")
    key, device = matches[0]
    problem = sensor_problem(device)
    if problem:
        raise BridgeError({
            "missing_config": "Missing motion configuration.",
            "offline": "The bridge reports that this motion sensor is offline.",
            "unsupported_range": "Unsupported or incomplete sensitivity range.",
        }[problem])
    return key, device


def registration_candidates(encoded: str) -> list:
    try:
        candidates = json.loads(base64.b64decode(encoded, validate=True))
    except ValueError:
        candidates = None
    if not isinstance(candidates, list) or not candidates:
        raise BridgeError("No Hue motion sensors found. Check the Hue integration and refresh.")
    for item in candidates:
        if (not isinstance(item, dict)
                or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", str(item.get("entry") or ""))
                or not re.fullmatch(r"[0-9a-fA-F]{16}", str(item.get("bridge_id")))
                or not re.fullmatch(ZIGBEE_ADDRESS, str(item.get("mac")))):
            raise BridgeError("Invalid Hue device information. Refresh the sensor list.")
    return candidates


def register(bridges: dict, candidates: list, address: str, renew: str | None) -> dict:
    """Add only by default. A renewal must name the same saved bridge as the identified entry."""
    if renew is not None:
        renew = renew.replace("Hue Bridge ", "Hue Hub ", 1)
    ip = local_ip(address)
    for row in bridges.values():
        if row["ip"] == ip and row["name"] != renew:
            raise BridgeError(f"IP already saved for {bridge_label(row['name'])}. No registrations changed.")
    used_names = {row["name"] for row in bridges.values()}
    if renew is not None and renew not in used_names:
        raise BridgeError("Choose an existing bridge name for renewal. No registrations changed.")

    bridge = {"ip": ip}
    config = request(bridge, "GET", "/config")
    identity = config.get("bridgeid") if isinstance(config, dict) else None
    if not isinstance(identity, str) or not re.fullmatch(r"[0-9a-fA-F]{16}", identity):
        raise BridgeError("Cannot identify a Hue Bridge at this IP. Check the address.")
    identity = identity.lower()
    matches = [item for item in candidates if item["bridge_id"].lower() == identity]
    entries = {item["entry"] for item in matches}
    if len(entries) != 1:
        raise BridgeError("Expected one Hue integration entry for this IP with a physical motion sensor.")
    entry = entries.pop()
    previous = bridges.get(entry)
    if renew:
        if not previous or previous["name"] != renew:
            raise BridgeError("This IP does not match the bridge chosen for renewal. No registrations changed.")
    elif previous:
        raise BridgeError(f"{bridge_label(previous['name'])} is already saved. Use renewal to change its IP or key.")
    if any(key != entry and (row.get("bridge_id") == identity or row["pin"] == bridge["pin"])
           for key, row in bridges.items()):
        raise BridgeError("This bridge is already registered under another Hue entry.")
    if previous and previous.get("bridge_id", identity) != identity:
        raise BridgeError("The physical bridge changed. Check the saved registration before continuing.")

    if previous:
        name = previous["name"]
    else:
        number = 1
        while f"Hue Hub {number}" in used_names:
            number += 1
        name = f"Hue Hub {number}"
    bridge.update(name=name, bridge_id=identity)
    if previous:
        bridge.update({k: previous[k] for k in ("alias", "hue_name") if k in previous})
    if hue_name := valid_name(config.get("name")):
        bridge["hue_name"] = hue_name
    result = request(bridge, "POST", "", {"devicetype": "homeassistant#motion_sensitivity"})
    if not isinstance(result, list) or len(result) != 1 or not isinstance(result[0], dict):
        raise BridgeError("Invalid registration response.")
    success = result[0].get("success")
    if not isinstance(success, dict) or not isinstance(success.get("username"), str) or not success["username"]:
        raise BridgeError("Press the bridge link button and register again.")
    bridge["user"] = success["username"]
    sensors = request(bridge, "GET", "/sensors/")
    if not isinstance(sensors, dict):
        raise BridgeError("Unable to verify the new key. Previous registrations are unchanged.")
    for item in matches:
        try:
            matching_sensor(sensors, item["mac"])
        except BridgeError:
            continue
        break
    else:
        raise BridgeError("No readable motion sensor matched this bridge. Previous registrations are unchanged.")
    updated = {**bridges, entry: bridge}
    commit_bridges(bridges, updated)
    return {"name": display_names(updated)[entry], "renewed": bool(renew)}


def set_sensitivity(bridge: dict, target: dict, level: str) -> dict:
    sensor = read_sensor(bridge, target)
    levels = [label.lower() for label in sensor["levels"]]
    if level.lower() not in levels:
        raise BridgeError("This level is not supported by the selected sensor.")
    value = levels.index(level.lower())
    if sensor["sensitivity"] == value:
        return sensor
    path = f"/sensors/{sensor['device_id']}/config"
    result = request(bridge, "PUT", path, {"sensitivity": value})
    if (not isinstance(result, list) or len(result) != 1
            or result[0] != {"success": {path + "/sensitivity": value}}):
        raise BridgeError("Bridge did not confirm the requested sensitivity. Refresh before retrying.")
    updated = read_sensor(bridge, target)
    if updated["device_id"] != sensor["device_id"] or updated["sensitivity"] != value:
        raise BridgeError("Change not yet confirmed. Refresh before retrying.")
    return updated


def diagnostic_value(value: object, pattern: str) -> str:
    """Only copy fields with a known public model or version format."""
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else "unknown"


def diagnose_bridge(bridge: dict) -> dict:
    """Inspect one registered bridge. Never emit raw responses or exception text."""
    report = {"https": "unconfirmed", "authentication": "unconfirmed"}
    try:
        config = request(bridge, "GET", "/config")
        report["https"] = "ok"
        if not isinstance(config, dict):
            return {**report, "error": "Configuration unavailable. Check registration."}
        report.update(
            model=diagnostic_value(config.get("modelid"), r"BSB[0-9]{3}"),
            firmware=diagnostic_value(config.get("swversion"), r"[0-9]{7,12}"),
            api_version=diagnostic_value(config.get("apiversion"), r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}"),
        )
        sensors = request(bridge, "GET", "/sensors/")
        if not isinstance(sensors, dict):
            return {**report, "error": "Sensor list unavailable. Check registration."}
    except BridgeError as error:
        return {**report, "error": str(error)}
    except (OSError, ValueError, http.client.HTTPException):
        return {**report, "error": "Unable to read bridge data. Check connection and firmware."}

    report["authentication"] = "ok"
    motion = [(key, device) for key, device in sensors.items()
              if isinstance(device, dict) and device.get("type") == "ZLLPresence"]
    addresses = Counter(motion_address(device) for _, device in motion)
    models = Counter()
    ranges = set()
    issues = Counter()
    for key, device in motion:
        models[diagnostic_value(device.get("modelid"), r"SML[0-9]{3}")] += 1
        address = motion_address(device)
        if not re.fullmatch(r"[0-9]+", key) or not re.fullmatch(ZIGBEE_ADDRESS, address):
            issues["invalid_identifier"] += 1
        elif addresses[address] != 1:
            issues["ambiguous_address"] += 1
        elif problem := sensor_problem(device):
            issues[problem] += 1
        else:
            ranges.add(device["config"]["sensitivitymax"])

    report.update(motion_sensors=len(motion), models=dict(models),
                  sensitivity_readable=len(motion) - sum(issues.values()),
                  supported_ranges=[f"0-{maximum}" for maximum in sorted(ranges)],
                  issues=dict(issues))
    return report


def diagnose(bridges: dict) -> int:
    """Report each bridge separately so an offline bridge cannot hide the others."""
    reports = [diagnose_bridge(bridge) for bridge in bridges.values()]
    result = {"helper_version": VERSION, "write_test": "not performed", "bridges": reports}
    if not reports:
        result["error"] = "No registered bridges. Register a bridge first."
    print(json.dumps(result, indent=2))
    return int(not reports or any("error" in report for report in reports))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--target-b64", help="Base64 JSON sensor target, bridge edit, removal or registration candidates")
    parser.add_argument("--renew", metavar="BRIDGE_NAME",
                        help="Explicitly replace only this bridge's access with --register")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--diagnose", action="store_true",
                         help="Check all registered bridges over HTTPS without changing settings")
    actions.add_argument("--refresh-names", action="store_true", help="Cache Hue Bridge names using HTTPS GET")
    actions.add_argument("--rename", action="store_true", help="Save a local alias or resume using the Hue name")
    actions.add_argument("--remove", action="store_true", help="Forget a local bridge with a confirmed target")
    actions.add_argument("--list", action="store_true", help="List registered bridges without keys")
    actions.add_argument("--register", metavar="IP", help="Identify and add a new bridge by IP")
    actions.add_argument("--read", action="store_true", help="Read the selected motion sensor")
    actions.add_argument("--set", metavar="LEVEL", help="Write a supported level and verify it")
    args = parser.parse_args(argv)
    if args.renew is not None and args.register is None:
        parser.error("--renew requires --register")
    try:
        bridges = load_bridges()
        if args.diagnose:
            return diagnose(bridges)
        if args.list:
            result = public_bridges(bridges)
        elif args.remove:
            result = remove_bridge(bridges, args.target_b64 or "")
        elif args.refresh_names or args.rename:
            result = update_names(bridges, (args.target_b64 or "") if args.rename else None)
        elif args.register is not None:
            candidates = registration_candidates(args.target_b64 or "")
            result = register(bridges, candidates, args.register, args.renew)
        else:
            target = parse_target(args.target_b64 or "")
            bridge = bridges.get(target["entry"])
            if bridge is None:
                raise BridgeError("Register the selected sensor's bridge first.")
            if args.read:
                result = read_sensor(bridge, target)
                result["hub"] = display_names(bridges)[target["entry"]]
            else:
                updated = set_sensitivity(bridge, target, args.set)
                result = {"sensitivity": updated["sensitivity"], "level": updated["level"]}
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except BridgeError as error:
        message = str(error)
    except (OSError, ValueError, http.client.HTTPException):
        message = "Check the Hue Bridge connection and private registration file."
    if args.read:
        # Clear old attributes even when the bridge is offline or not yet paired.
        print(json.dumps({"device_id": "unknown", "error": message}))
        return 0
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
