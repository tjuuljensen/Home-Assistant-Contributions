#!/usr/bin/env python3
"""Read Hue motion schedules, edit start times, adjust sensitivity and register a local bridge.

Usage: python3 /config/utils/hue-motion-sensor-hub-data.py --help
Inputs: base64 JSON with one sensor for read/set or Hue Bridge candidates for registration.
Use --diagnose for an anonymous GET-only summary of all registered bridges.
Use --read-schedule with --target-b64 for a GET-only physical or area schedule.
Use --set-timeslot with the same target plus slot, revision and start_time (HH:MM).
It writes one existing start time and verifies the complete schedule by reading it back.
Schedule output contains local labels and times. Keep it private.
Outputs: JSON sensor data or public bridge labels. Diagnostics omit credentials.
Registration creates a Hue user and saves a private file in /config/data.
Name refresh, local aliases and confirmed removal update only that file.
Only --set changes sensitivity. Physical sensors prefer V2 with V1 compatibility.
If --set reports changing, use --verify-set with the returned verification
in the original target for GET-only confirmation. Never resend a pending write.
MotionAware uses v2 and reads Home Assistant's entity registry for service IDs.
--sync-ips and --refresh-names follow a changed Hue integration IP only after
an authenticated, certificate-pinned V2 GET confirms the saved hardware ID.
Requires Python 3.9+, a writable configuration directory and a local Hue Bridge.
Author: Torsten Juul-Jensen
Version: 3.1.0
Changelog:
    3.1.0: Follow verified Hue integration IP changes without pairing again.
    3.0.1: Identify failed bridges and report address mismatches during refresh.
    3.0.0: Check physical service ownership at registration and before schedule edits.
           Prefer V2 sensitivity and verify delayed changes without rewriting.
    2.7.0: Edit one fixed start time with revision checks and verified readback.
    2.6.0: Read existing fixed-time schedules for physical sensors and MotionAware.
    2.5.0: Discover MotionAware areas and verify individual service changes.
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
from copy import deepcopy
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


VERSION = "3.1.0"
ENTITY_REGISTRY = Path("/config/.storage/core.entity_registry")
RESOURCE_ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
SERVICES = ("convenience", "security")
AREA = "motion_area_configuration"
ZIGBEE_ADDRESS = r"(?:[a-fA-F0-9]{2}:){7}[a-fA-F0-9]{2}"
REGISTRY = Path("/config/data/hue-motion-sensitivity.json")
LEVELS = {
    2: ("Low", "Medium", "High"),
    4: ("Very low", "Low", "Medium", "High", "Very high"),
}
LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class BridgeError(Exception):
    """A message safe to display in Home Assistant."""


class BridgeAccessError(BridgeError):
    """A connection or authorization failure. Check the IP and registration."""


def parse_target(encoded: str) -> dict:
    try:
        target = json.loads(base64.b64decode(encoded, validate=True))
        if (isinstance(target, dict)
                and re.fullmatch(r"binary_sensor\.[a-z0-9_]+", str(target.get("entity")))
                and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", str(target.get("entry") or ""))):
            if target.get("area") is True and "mac" not in target:
                if target.get("motion_service", "convenience") in SERVICES:
                    return target
            elif "area" not in target and "motion_service" not in target and re.fullmatch(
                    ZIGBEE_ADDRESS, str(target.get("mac"))):
                return target
    except ValueError:
        pass
    raise BridgeError("Select a Hue sensor or a MotionAware area with a valid service.")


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
    config = request(row, "GET", "/config")
    if not isinstance(config, dict):
        raise BridgeError("Cannot read the bridge configuration. Check registration.")
    if "bridge_id" in row and str(config.get("bridgeid")).lower() != row["bridge_id"]:
        raise BridgeError("Bridge ID does not match. Verify the address in the Hue app.")
    name = valid_name(config.get("name"))
    if not name:
        raise BridgeError("Check the bridge name in the Hue app.")
    return name


def hue_hosts(entries: set) -> dict:
    """Only unambiguous, enabled Hue entries with private IPv4 addresses qualify."""
    if not entries:
        return {}
    try:
        path = ENTITY_REGISTRY.with_name("core.config_entries")
        rows = json.loads(path.read_bytes())["data"]["entries"]
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    if not isinstance(rows, list):
        return {}
    hosts, seen = {}, set()
    for row in rows:
        if not isinstance(row, dict) or row.get("domain") != "hue" or row.get("disabled_by"):
            continue
        entry = row.get("entry_id")
        if not isinstance(entry, str):
            continue
        if entry in seen:
            hosts.pop(entry, None)
            continue
        seen.add(entry)
        try:
            hosts[entry] = local_ip(str(row["data"]["host"]))
        except (BridgeError, TypeError, KeyError):
            continue
    counts = Counter(hosts.values())
    return {entry: ip for entry, ip in hosts.items() if entry in entries and counts[ip] == 1}


def refresh_reads(bridges: dict, read, hosts: dict | None = None) -> tuple[dict, list]:
    """Keep good reads and report only safe, per-bridge failures to the setup card."""
    def fetch(entry):
        try:
            return read(entry)
        except BridgeError as error:
            return error
        except TimeoutError:
            return BridgeAccessError("Connection timed out. Check power and network access.")
        except ConnectionRefusedError:
            return BridgeAccessError("Connection refused. Check the bridge IP and network access.")
        except ssl.SSLError:
            return BridgeAccessError("Could not establish a secure connection. Verify the bridge IP.")
        except (ValueError, http.client.HTTPException):
            return BridgeError("Invalid bridge response. Check the bridge firmware.")
        except OSError:
            return BridgeAccessError("Cannot reach the bridge. Check power and network access.")

    values, failures = {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for entry, value in zip(bridges, pool.map(fetch, bridges)):
            if isinstance(value, BridgeError):
                failures[entry] = value
            else:
                values[entry] = value
    if hosts is None:
        hosts = hue_hosts(set(failures))
    issues = []
    for entry, error in failures.items():
        row = bridges[entry]
        issue = dict(number=bridge_label(row["name"]), ip=row["ip"], error=str(error),
                     access_error=isinstance(error, BridgeAccessError))
        if entry in hosts and hosts[entry] != row["ip"]:
            issue["integration_ip"] = hosts[entry]
        issues.append(issue)
    return values, issues


def sync_ips(bridges: dict) -> tuple[dict, dict]:
    """Commit only verified address changes, preserving every other registration field."""
    hosts = hue_hosts(set(bridges))
    changed = {key: bridges[key] for key, ip in hosts.items() if bridges[key]["ip"] != ip}
    occupied = {row["ip"] for row in bridges.values()}

    def verify(key):
        row, ip = changed[key], hosts[key]
        if ip in occupied:
            raise BridgeError("The suggested IP belongs to another saved bridge. Check both registrations.")
        identity = row.get("bridge_id")
        if not isinstance(identity, str) or not re.fullmatch("[0-9a-f]{16}", identity):
            raise BridgeAccessError("No saved hardware ID. Verify the bridge before renewing.")
        # request() checks the saved pin on this socket before sending the existing key.
        resources = v2(dict(row, ip=ip), "bridge")
        if (len(resources) != 1 or resources[0].get("type") != "bridge"
                or not isinstance(resources[0].get("bridge_id"), str)
                or resources[0]["bridge_id"].lower() != identity):
            raise BridgeError("Hardware ID mismatch. Check the bridge in the Philips Hue integration.")
        return ip

    verified, issues = refresh_reads(changed, verify, hosts)
    for issue in issues:
        issue["verification"] = True
    updated = bridges.copy()
    if verified:
        if hue_hosts(set(bridges)) != hosts:
            raise BridgeError("Hue addresses changed during verification. Refresh and retry.")
        for key, ip in verified.items():
            updated[key] = dict(bridges[key], ip=ip)
        commit_bridges(bridges, updated)
    return updated, {"previous_ips": [bridges[key]["ip"] for key in verified], "issues": issues}


def update_names(bridges: dict, edit: str | None = None) -> dict:
    """Refresh all names, or edit the selected registration with a stale-selection guard."""
    issues = []
    if edit is None:
        bridges, result = sync_ips(bridges)
        issues = result["issues"]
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

    names, name_issues = refresh_reads({key: updated[key] for key in refresh},
                                       lambda key: read_bridge_name(updated[key]))
    for key, name in names.items():
        updated[key]["hue_name"] = name
    commit_bridges(bridges, updated)
    blocked = {issue["number"] for issue in issues}
    issues.extend(issue for issue in name_issues if issue["number"] not in blocked)
    return bridge_result(before, updated, issues)


def bridge_result(before: dict, updated: dict, issues: list | None = None) -> dict:
    """Let the dashboard follow a surviving bridge even if its display label changed."""
    rows = public_bridges(updated)
    for row in rows:
        row["previous_name"] = before[row["entry"]]
    return {"bridges": rows, "failed": len(issues or []), "issues": issues or []}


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
        headers = {"Content-Type": "application/json"}
        if method == "GET" and suffix == "/config" and "user" not in bridge:
            # First contact during setup. Bind the later POST and verification to this certificate.
            bridge["pin"] = pin
            path = "/api/config"
        else:
            if pin != bridge["pin"]:
                raise BridgeAccessError("Bridge certificate changed. Verify the IP before renewing access.")
            if suffix.startswith("/clip/v2/resource/"):
                path = suffix
                headers["hue-application-key"] = bridge["user"]
            else:
                path = "/api/" if method == "POST" else "/api/" + quote(bridge["user"], safe="") + suffix
        body = json.dumps(payload) if payload is not None else None
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        if response.status in (401, 403):
            raise BridgeAccessError("Bridge denied access. Check whether the package key was revoked.")
        if response.status != 200:
            raise BridgeError(f"Bridge returned HTTP {response.status}. Check the bridge and retry.")
        return json.loads(response.read())
    finally:
        connection.close()


def v2(bridge: dict, resource: str, payload: dict | None = None) -> list:
    result = request(bridge, "GET" if payload is None else "PUT",
                     "/clip/v2/resource/" + resource, payload)
    if (not isinstance(result, dict) or result.get("errors") != []
            or not isinstance(result.get("data"), list)
            or not all(isinstance(item, dict) for item in result["data"])):
        raise BridgeError("Hue could not confirm the V2 request. Refresh before retrying.")
    return result["data"]


def registry_services() -> dict:
    """Room devices can host multiple areas. Only the entity identifies a service."""
    try:
        rows = json.loads(ENTITY_REGISTRY.read_bytes())["data"]["entities"]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise BridgeError("Cannot read the Home Assistant entity registry.") from error
    result = {}
    for row in rows:
        entity, entry, uid = row.get("entity_id"), row.get("config_entry_id"), row.get("unique_id")
        if (row.get("platform") == "hue" and not row.get("disabled_by")
                and isinstance(entry, str) and isinstance(entity, str)
                and re.fullmatch(r"binary_sensor\.[a-z0-9_]+", entity)
                and isinstance(uid, str) and re.fullmatch(RESOURCE_ID, uid)):
            key = (entry, entity)
            result[key] = uid if key not in result else None
    return result


def area_links(areas: list) -> dict:
    """Map each service ID to exactly one area. Reject conflicting references."""
    links = {}
    seen = set()
    for area in areas:
        rid = area.get("id")
        if (area.get("type") != AREA or not re.fullmatch(RESOURCE_ID, str(rid))
                or rid in seen or not isinstance(area.get("services"), list)):
            raise BridgeError("Invalid or duplicate MotionAware area.")
        seen.add(rid)
        kinds = set()
        for ref in area["services"]:
            if not isinstance(ref, dict):
                raise BridgeError("Invalid MotionAware service reference.")
            kind, uid = ref.get("rtype"), ref.get("rid")
            if kind not in ("convenience_area_motion", "security_area_motion"):
                continue
            if not re.fullmatch(RESOURCE_ID, str(uid)) or uid in links or kind in kinds:
                raise BridgeError("Invalid or ambiguous MotionAware service.")
            kinds.add(kind)
            links[uid] = area
    return links


def discover_areas(bridges: dict) -> dict:
    """A missing registry or an offline bridge must not suppress physical sensors."""
    try:
        registry = registry_services()
    except BridgeError as error:
        return {"entities": [], "failed": len(bridges), "registry_error": str(error)}

    def discover(entry):
        candidates = {entity: uid for (key, entity), uid in registry.items() if key == entry and uid}
        if not candidates:
            return []
        links = area_links(v2(bridges[entry], AREA))
        return [entity for entity, uid in candidates.items() if uid in links]

    results, issues = refresh_reads(bridges, discover)
    return {"entities": sorted(entity for group in results.values() for entity in group),
            "failed": len(issues), "issues": issues}


def service_info(area: dict, service: str, resources: list) -> dict:
    kind = service + "_area_motion"
    ids = [ref["rid"] for ref in area["services"] if ref.get("rtype") == kind]
    missing = {"levels": [], "level": "Unavailable", "status": "Unavailable"}
    if len(ids) != 1:
        return missing
    matches = [item for item in resources if item.get("id") == ids[0]]
    if len(matches) != 1:
        return missing
    item = matches[0]
    owner = item.get("owner")
    if (item.get("type") != kind or not isinstance(owner, dict)
            or owner.get("rtype") != AREA or owner.get("rid") != area["id"]
            or type(item.get("enabled")) is not bool):
        return missing
    info = dict(missing, id=ids[0], enabled=item["enabled"],
                status="Enabled" if item["enabled"] else "Disabled")
    sensitivity = item.get("sensitivity")
    if isinstance(sensitivity, dict):
        maximum, value = sensitivity.get("sensitivity_max"), sensitivity.get("sensitivity")
        if (type(maximum) is int and maximum in LEVELS
                and type(value) is int and 0 <= value <= maximum):
            info.update(levels=LEVELS[maximum], level=LEVELS[maximum][value],
                        sensitivity=value, sensitivitymax=maximum)
    return info


def area_snapshot(bridge: dict, area: dict) -> dict:
    result = {"device_id": area["id"], "name": area.get("name"), "kind": "MotionAware",
              "health": area.get("health", "unknown"), "on": area.get("enabled") is True}
    for service in SERVICES:
        rows = v2(bridge, service + "_area_motion")
        result[service] = service_info(area, service, rows)
    result["writable"] = (result["on"] and result["health"] == "healthy"
                          and all(result[key]["levels"] for key in SERVICES))
    return result


def read_area(bridge: dict, target: dict) -> dict:
    uid = registry_services().get((target["entry"], target["entity"]))
    if not uid:
        raise BridgeError("Cannot identify the Hue motion entity. Refresh the sensor list.")
    area = area_links(v2(bridge, AREA)).get(uid)
    if area is None:
        raise BridgeError("No matching MotionAware area on this bridge.")
    snapshot = area_snapshot(bridge, area)
    if not any(snapshot[key].get("id") == uid for key in SERVICES):
        raise BridgeError("The MotionAware service does not match its area.")
    return dict(snapshot, source_entity=target["entity"])


def set_area_sensitivity(bridge: dict, target: dict, level: str) -> dict:
    before = read_area(bridge, target)
    service = target.get("motion_service", "convenience")
    other = "security" if service == "convenience" else "convenience"
    if not before["writable"]:
        raise BridgeError("Check area health, enabled state and both service ranges before writing.")
    selected = before[service]
    levels = [label.lower() for label in selected["levels"]]
    if level.lower() not in levels:
        raise BridgeError("Unsupported sensitivity for this MotionAware service.")
    value = levels.index(level.lower())
    if selected["sensitivity"] == value:
        return selected
    kind, rid = service + "_area_motion", selected["id"]
    ack = v2(bridge, kind + "/" + rid, {"sensitivity": {"sensitivity": value}})
    if len(ack) != 1 or ack[0].get("rid") != rid or ack[0].get("rtype") != kind:
        raise BridgeError("Unexpected MotionAware acknowledgement. Check both levels in Hue.")
    after = read_area(bridge, target)
    expected = dict(selected, sensitivity=value, level=selected["levels"][value])
    if (after["device_id"] != before["device_id"] or not after["writable"]
            or after[service] != expected or after[other] != before[other]):
        raise BridgeError("MotionAware verification failed. Check both services in Hue before retrying.")
    return after[service]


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


class MotionIdentityError(BridgeError):
    """A physical service cannot be bound to exactly one registered device."""


def physical_motion(bridge: dict, key: str, uid: str) -> tuple[dict, dict]:
    """Require the registry, legacy address and both ownership links to agree."""
    motions = v2(bridge, "motion")
    matches = [m for m in motions if m.get("id_v1") == "/sensors/" + key or m.get("id") == uid]
    if len(matches) != 1:
        raise MotionIdentityError("Expected one registered Hue motion service.")
    motion = matches[0]
    owner = motion.get("owner")
    if (motion.get("type") != "motion" or motion.get("id") != uid
            or motion.get("id_v1") != "/sensors/" + key or not isinstance(owner, dict)
            or owner.get("rtype") != "device" or not isinstance(owner.get("rid"), str)
            or not re.fullmatch(RESOURCE_ID, owner["rid"])):
        raise MotionIdentityError("The Hue motion service does not match the selected sensor.")
    service = {"rtype": "motion", "rid": uid}
    devices = [d for d in v2(bridge, "device") if d.get("id") == owner["rid"]
               or (isinstance(d.get("services"), list) and service in d["services"])]
    if (len(devices) != 1 or devices[0].get("type") != "device"
            or devices[0].get("id") != owner["rid"]
            or not isinstance(devices[0].get("services"), list)
            or devices[0]["services"].count(service) != 1):
        raise MotionIdentityError("Inconsistent Hue motion sensor ownership.")
    return motion, devices[0]


def physical_snapshot(bridge: dict, target: dict, api: str, *, sensors: dict | None = None) -> tuple[dict, str | None]:
    """Keep the numeric dashboard ID and legacy metadata separate from the PUT target."""
    if sensors is None:
        sensors = request(bridge, "GET", "/sensors/")
    if not isinstance(sensors, dict):
        raise BridgeError("Unable to read sensors. Check bridge registration.")
    key, device = matching_sensor(sensors, target["mac"], allow_missing_range=api == "auto")
    config = device["config"]
    maximum, value = config.get("sensitivitymax"), config.get("sensitivity")
    pending = config.get("pending", [])
    if not isinstance(pending, list):
        raise BridgeError("Invalid pending configuration on the Hue sensor.")
    status = "changing" if "sensitivity" in pending else "set"
    rid = None
    if api == "auto":
        uid = registry_services().get((target["entry"], target["entity"]))
        if not uid:
            raise BridgeError("Check the registered Hue motion entity before using V2.")
        motion, owner = physical_motion(bridge, key, uid)
        product = owner.get("product_data", {})
        if not isinstance(product, dict) or product.get("model_id", device.get("modelid")) != device.get("modelid"):
            raise BridgeError("Inconsistent Hue sensor model.")
        if "sensitivity" in motion:
            feature = motion["sensitivity"]
            if not isinstance(feature, dict) or feature.get("status") not in ("set", "changing"):
                raise BridgeError("Missing or unknown V2 sensitivity status.")
            limit, current = feature.get("sensitivity_max"), feature.get("sensitivity")
            if (type(limit) is not int or limit not in LEVELS or type(current) is not int
                    or not 0 <= current <= limit or (maximum is not None and maximum != limit)):
                raise BridgeError("Unsupported or inconsistent V2 sensitivity range.")
            # V1 and V2 are sampled separately. Either can still be pending.
            if feature["status"] == "changing":
                status = "changing"
            if status == "set" and value is not None and current != value:
                raise BridgeError("Hue sensitivity readings disagree. Refresh before retrying.")
            rid, maximum, value = uid, limit, current
    if maximum is None or value is None:
        raise BridgeError("No supported sensitivity range on this sensor.")
    info = {field: device.get(field) for field in ("name", "productname", "modelid", "swversion", "state")}
    return {**info, "kind": "Physical", "config": config, "device_id": key, "source_entity": target["entity"],
            "sensitivity_api": "v2" if rid else "v1", "sensitivity_status": status,
            "sensitivity": value, "sensitivitymax": maximum, "writable": status == "set",
            "level": LEVELS[maximum][value], "levels": LEVELS[maximum], "on": config.get("on")}, rid


def read_sensor(bridge: dict, target: dict, api: str = "auto") -> dict:
    if target.get("area"):
        return read_area(bridge, target)
    return physical_snapshot(bridge, target, api)[0]


def matching_sensor(sensors: dict, address: str, *, allow_missing_range: bool = False) -> tuple[str, dict]:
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
    if (allow_missing_range and problem == "unsupported_range"
            and not {"sensitivity", "sensitivitymax"}.intersection(device["config"])):
        return key, device
    if problem:
        raise BridgeError({
            "missing_config": "Missing motion configuration.",
            "offline": "The bridge reports that this motion sensor is offline.",
            "unsupported_range": "Unsupported or incomplete sensitivity range.",
        }[problem])
    return key, device


class ScheduleError(BridgeError):
    def __init__(self, message, status="unsupported"):
        super().__init__(message)
        self.status = status


def schedule_require(condition, message="Unsupported Hue schedule format."):
    if not condition:
        raise ScheduleError(message)


def single_resource(rows, description):
    if len(rows) > 1:
        raise ScheduleError(f"Multiple matching {description}.", "ambiguous")
    schedule_require(rows, f"Missing or inconsistent {description}.")
    return rows[0]


def reference(kind, rid):
    schedule_require(isinstance(rid, str) and re.fullmatch(RESOURCE_ID, rid))
    return {"rtype": kind, "rid": rid}


def resolve_resource(rows, ref):
    kind = ref["rtype"]
    row = single_resource([r for r in rows if r.get("id") == ref["rid"]], kind)
    schedule_require(row.get("type") == kind)
    return row


def schedule_source(bridge, target):
    """Resolve the device and service together. An area entity can point at security."""
    uid = registry_services().get((target["entry"], target["entity"]))
    if not uid:
        raise BridgeError("Check the registered Hue motion entity.")
    if target.get("area"):
        area = area_links(v2(bridge, AREA)).get(uid)
        schedule_require(area, "The selected entity does not identify a MotionAware area.")
        source = reference(AREA, area["id"])
        kind = "convenience_area_motion"
        ref = single_resource([r for r in area["services"] if r.get("rtype") == kind], kind)
        service = reference(kind, ref["rid"])
        if uid != service["rid"]:
            security = resolve_resource(v2(bridge, "security_area_motion"),
                                        reference("security_area_motion", uid))
            schedule_require(security.get("owner") == source)
        motion = resolve_resource(v2(bridge, kind), service)
        schedule_require(motion.get("owner") == source)
        schedule_require(type(area.get("enabled")) is bool)
        info = {"kind": "MotionAware", "area_enabled": area["enabled"],
                "health": area.get("health", "unknown")}
    else:
        sensors = request(bridge, "GET", "/sensors/")
        if not isinstance(sensors, dict):
            raise BridgeError("Sensor list unavailable.")
        key, _ = matching_sensor(sensors, target["mac"], allow_missing_range=True)
        try:
            motion, device = physical_motion(bridge, key, uid)
        except MotionIdentityError as error:
            raise ScheduleError(str(error)) from error
        service = reference("motion", uid)
        source = reference("device", device["id"])
        schedule_require(motion["owner"] == source)
        info = {"kind": "Physical"}
    schedule_require(type(motion.get("enabled")) is bool)
    info["service_enabled"] = motion["enabled"]
    return source, service, info


def schedule_instance(bridge, source, service):
    matches = []
    for row in v2(bridge, "behavior_instance"):
        config = row["configuration"]
        # Other Hue scripts have their own configuration shapes.
        origin = config.get("source")
        motion = config.get("motion")
        link = motion.get("motion_service") if isinstance(motion, dict) else None
        if not (isinstance(origin, dict) and origin.get("rid") == source["rid"]
                or isinstance(link, dict) and link.get("rid") == service["rid"]):
            continue
        schedule_require(origin == source and link == service, "Incomplete schedule references.")
        schedule_require(row.get("type") == "behavior_instance" and type(row.get("enabled")) is bool)
        matches.append(row)
    return single_resource(matches, "motion schedules") if matches else None


def schedule_label(row):
    name = row["metadata"]["name"]
    schedule_require(isinstance(name, str) and name.strip() and len(name) <= 255)
    return name


def schedule_slots(bridge, motion):
    """Keep Hue order. Resolve only single-group, single-action fixed-clock slots."""
    where = motion["where"]
    schedule_require(isinstance(where, list) and len(where) == 1, "Expected one room or zone.")
    group = where[0]["group"]
    kind = group["rtype"]
    schedule_require(kind in ("room", "zone") and group == reference(kind, group["rid"]))
    room = schedule_label(resolve_resource(v2(bridge, kind), group))
    slots = motion["when"]["timeslots"]
    schedule_require(isinstance(slots, list) and slots, "Missing time slots.")
    scenes = None
    result = []
    for number, slot in enumerate(slots, 1):
        start = slot["start_time"]
        schedule_require(start["type"] == "time", "Only fixed start times are supported.")
        clock = start["time"]
        hour, minute = clock["hour"], clock["minute"]
        schedule_require(type(hour) is int and 0 <= hour < 24 and type(minute) is int
                         and 0 <= minute < 60 and clock.get("second", 0) == 0)
        on, off = slot["on_motion"]["recall_single"], slot["on_no_motion"]["recall_single"]
        schedule_require(isinstance(on, list) and isinstance(off, list) and len(on) == len(off) == 1,
                         "Multiple or missing actions in a slot.")
        action, scene = on[0]["action"], None
        if isinstance(action, dict):
            ref = action["recall"]
            schedule_require(ref == reference("scene", ref["rid"]))
            if scenes is None:
                scenes = v2(bridge, "scene")
            row = resolve_resource(scenes, ref)
            schedule_require(row.get("group") == group, "Scene belongs to another group.")
            action, scene = "recall_scene", schedule_label(row)
        else:
            schedule_require(action == "last_on", "Unsupported motion action.")
        after = slot["on_no_motion"]["after"]
        timeout = after["minutes"]
        schedule_require(type(timeout) is int and timeout >= 0 and set(after) == {"minutes"}
                         and off[0]["action"] == "all_off", "Unsupported inactivity action or duration.")
        result.append(dict(slot=number, start=f"{hour:02d}:{minute:02d}", on_motion=action,
                           scene=scene, timeout=timeout, on_no_motion="all_off"))
    for index, slot in enumerate(result):
        result[index - 1]["end"] = slot["start"]
    schedule_require(len({s["start"] for s in result}) == len(result)
                     and sum(s["end"] <= s["start"] for s in result) == 1,
                     "Duplicate or unordered slot starts.")
    return room, result


def schedule_revision(target, instance):
    config = instance["configuration"]
    identity = [target["entry"], config["source"], config["motion"]["motion_service"],
                instance["id"], instance["script_id"], instance["enabled"], config]
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def schedule_snapshot(bridge, target):
    """Keep the original Hue configuration private, separate from the HA response."""
    try:
        source, service, info = schedule_source(bridge, target)
        instance = schedule_instance(bridge, source, service)
        if instance is None:
            return dict(info, status="not_configured", enabled=None, editable=False,
                        timeslot_count=0, timeslots=[]), None
        config = instance["configuration"]
        room, slots = schedule_slots(bridge, config["motion"])
        zone = request(bridge, "GET", "/config").get("timezone")
        reference("behavior_instance", instance["id"])
        editable = instance["enabled"] and (info["kind"] == "Physical"
                                            or (info["area_enabled"] and info["health"] == "healthy"))
        return dict(info, status="ok", room=room, enabled=instance["enabled"],
                    timezone=zone if isinstance(zone, str) else None, editable=editable,
                    revision=schedule_revision(target, instance),
                    timeslot_count=len(slots), timeslots=slots), instance
    except (AttributeError, KeyError, TypeError, IndexError):
        raise ScheduleError("Incomplete Hue schedule or resource data.") from None


def read_schedule(bridge, target):
    return schedule_snapshot(bridge, target)[0]


def set_timeslot(bridge, target):
    """Write at most once. A missing acknowledgement still requires a fresh read."""
    slot, start, revision = target["slot"], target["start_time"], target["revision"]
    schedule_require(type(slot) is int and slot > 0 and isinstance(start, str)
                     and re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", start)
                     and isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{64}", revision),
                     "Supply a slot number, revision and start time in HH:MM.")
    before, instance = schedule_snapshot(bridge, target)
    schedule_require(before["editable"], "This schedule is unavailable for editing.")
    if before["revision"] != revision:
        raise ScheduleError("Schedule changed. Refresh and review the slot.", "conflict")
    starts = [row["start"] for row in before["timeslots"]]
    schedule_require(slot <= len(starts), "Select an existing slot.")
    index = slot - 1
    old = starts[index]
    if old == start:
        return dict(before, changed=False)
    # Preserve the clock order even with two slots or a rotated list across midnight.
    schedule_require(not any(min(old, start) <= t <= max(old, start)
                             for i, t in enumerate(starts) if i != index),
                     "The start time would cross or duplicate another slot.")
    expected = deepcopy(instance)
    config = expected["configuration"]
    clock = config["motion"]["when"]["timeslots"][index]["start_time"]["time"]
    clock.update(hour=int(start[:2]), minute=int(start[3:]))
    expected_revision = schedule_revision(target, expected)
    ref = reference("behavior_instance", instance["id"])
    # Recheck after resolving rooms, scenes and the local clock.
    latest = schedule_instance(bridge, config["source"], config["motion"]["motion_service"])
    if not latest or any(latest.get(k) != instance[k]
                         for k in ("id", "script_id", "enabled", "configuration")):
        raise ScheduleError("Schedule changed. Refresh and review the slot.", "conflict")

    acknowledged = False
    try:
        reply = v2(bridge, "behavior_instance/" + ref["rid"], {"configuration": config})
        acknowledged = (len(reply) == 1 and reply[0].get("rid") == ref["rid"]
                        and reply[0].get("rtype") == ref["rtype"])
    except (BridgeError, OSError, ValueError, http.client.HTTPException):
        pass
    try:
        after = read_schedule(bridge, target)
    except (BridgeError, OSError, ValueError, http.client.HTTPException):
        after = {}
    expected_rows = deepcopy(before["timeslots"])
    expected_rows[index]["start"] = expected_rows[index - 1]["end"] = start
    if not acknowledged or after != dict(before, revision=expected_revision, timeslots=expected_rows):
        raise ScheduleError("Write not confirmed. Check Hue and refresh before retrying.",
                            "verification_failed")
    return dict(after, changed=True)


def registration_candidates(encoded: str) -> list:
    try:
        candidates = json.loads(base64.b64decode(encoded, validate=True))
    except ValueError:
        candidates = None
    if not isinstance(candidates, list) or not candidates:
        raise BridgeError("No Hue motion sensors found. Check the Hue integration and refresh.")
    for item in candidates:
        if (not isinstance(item, dict)
                or not isinstance(item.get("entry"), str)
                or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", item["entry"])
                or not isinstance(item.get("bridge_id"), str)
                or not re.fullmatch(r"[0-9a-fA-F]{16}", item["bridge_id"])
                or not ("mac" in item or "entity" in item)
                or ("mac" in item and not re.fullmatch(ZIGBEE_ADDRESS, str(item["mac"])))
                or ("entity" in item and not re.fullmatch(r"binary_sensor\.[a-z0-9_]+", str(item["entity"])))):
            raise BridgeError("Invalid Hue device information. Refresh the sensor list.")
    return candidates


def registration_matches(bridges: dict, candidates: list, identity: str) -> list:
    """A migrated parent can advertise both its saved hardware ID and a previous ID."""
    matches = []
    for item in candidates:
        if item["bridge_id"].lower() != identity:
            continue
        saved = bridges.get(item["entry"], {}).get("bridge_id")
        # Ignore an alias only when this very same target also advertises its saved ID.
        if (isinstance(saved, str) and re.fullmatch("[0-9a-f]{16}", saved) and saved != identity
                and any(other["entry"] == item["entry"] and other["bridge_id"].lower() == saved
                        and other.get("mac") == item.get("mac") and other.get("entity") == item.get("entity")
                        for other in candidates)):
            continue
        matches.append(item)
    if len({item["entry"] for item in matches}) != 1:
        raise BridgeError("Expected one Hue integration entry for this IP with a motion sensor or area.")
    return matches


def register(bridges: dict, candidates: list, address: str, renew: str | None, api: str = "auto") -> dict:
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
    matches = registration_matches(bridges, candidates, identity)
    entry = matches[0]["entry"]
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
    if api == "auto" and any("entity" in item and "mac" in item for item in matches):
        registry = registry_services()
        matches = [item for item in matches if "entity" in item and registry.get((entry, item["entity"]))]
        if not matches:
            raise BridgeError("Check native Hue entity discovery before registering the bridge.")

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
    verify_registration(bridge, matches, api)
    updated = {**bridges, entry: bridge}
    commit_bridges(bridges, updated)
    return {"name": display_names(updated)[entry], "renewed": bool(renew)}


def verify_registration(bridge: dict, matches: list, api: str) -> None:
    physical = [item for item in matches if "mac" in item]
    if physical:
        sensors = request(bridge, "GET", "/sensors/")
        if not isinstance(sensors, dict):
            raise BridgeError("Unable to verify the new key. Previous registrations are unchanged.")
        for item in physical:
            try:
                if api == "auto" and "entity" in item:
                    physical_snapshot(bridge, item, api, sensors=sensors)
                else:
                    # Preserve explicit V1 mode and older MAC-only CLI candidates.
                    matching_sensor(sensors, item["mac"])
                return
            except BridgeError:
                continue
    virtual = [item for item in matches if "mac" not in item]
    if virtual:
        registry = registry_services()
        links = area_links(v2(bridge, AREA))
        for item in virtual:
            uid = registry.get((item["entry"], item["entity"]))
            if uid in links:
                snapshot = area_snapshot(bridge, links[uid])
                if any(snapshot[key].get("id") == uid and snapshot[key]["levels"] for key in SERVICES):
                    return
    raise BridgeError("No readable motion sensor or area matched. Previous registrations are unchanged.")


def sensitivity_revision(target: dict, sensor: dict, rid: str | None, value: int) -> str:
    """Bind later GETs to the original service, range and requested level."""
    fields = [target["entry"], target["entity"], target["mac"], sensor["device_id"],
              sensor["modelid"], rid, sensor["sensitivitymax"], value]
    return hashlib.sha256(json.dumps(fields).encode()).hexdigest()


def verify_sensitivity(bridge: dict, target: dict, api: str, revision: str) -> dict:
    sensor, rid = physical_snapshot(bridge, target, api)
    if sensitivity_revision(target, sensor, rid, sensor["sensitivity"]) != revision:
        raise BridgeError("Sensor or sensitivity changed. Check Hue and refresh before retrying.")
    if sensor["sensitivity_status"] == "changing":
        sensor["verification"] = revision
    return sensor


def set_sensitivity(bridge: dict, target: dict, level: str, api: str = "auto") -> dict:
    if target.get("area"):
        return set_area_sensitivity(bridge, target, level)
    sensor, rid = physical_snapshot(bridge, target, api)
    if not sensor["writable"]:
        raise BridgeError("Sensitivity is still changing. Wait and refresh before applying another level.")
    levels = [label.lower() for label in sensor["levels"]]
    if level.lower() not in levels:
        raise BridgeError("This level is not supported by the selected sensor.")
    value = levels.index(level.lower())
    if sensor["sensitivity"] == value:
        return sensor
    revision = sensitivity_revision(target, sensor, rid, value)
    # Choose the endpoint once. A failed response may still mean Hue applied the write.
    if rid:
        ack = v2(bridge, "motion/" + rid, {"sensitivity": {"sensitivity": value}})
        confirmed = len(ack) == 1 and ack[0].get("rid") == rid and ack[0].get("rtype") == "motion"
    else:
        path = f"/sensors/{sensor['device_id']}/config"
        result = request(bridge, "PUT", path, {"sensitivity": value})
        confirmed = result == [{"success": {path + "/sensitivity": value}}]
    if not confirmed:
        raise BridgeError("Bridge did not confirm the requested sensitivity. Refresh before retrying.")
    return verify_sensitivity(bridge, target, api, revision)


def diagnostic_value(value: object, pattern: str) -> str:
    """Only copy fields with a known public model or version format."""
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else "unknown"


def diagnose_areas(bridge: dict) -> dict:
    areas = v2(bridge, AREA)
    area_links(areas)
    report = {"areas": len(areas), "enabled": sum(a.get("enabled") is True for a in areas),
              "healthy": sum(a.get("health") == "healthy" for a in areas)}
    for service in SERVICES:
        rows = v2(bridge, service + "_area_motion") if areas else []
        readings = [service_info(area, service, rows) for area in areas]
        readable = [item for item in readings if item["levels"]]
        report[service] = {"readable": len(readable), "missing_or_unsupported": len(areas) - len(readable),
                           "enabled": sum(item.get("enabled") is True for item in readings),
                           "maxima": sorted({item["sensitivitymax"] for item in readable})}
    return report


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
    if report["model"] == "BSB003":
        try:
            report["motionaware"] = diagnose_areas(bridge)
        except (BridgeError, OSError, ValueError, http.client.HTTPException):
            report["error"] = "Could not verify MotionAware services."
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
    actions.add_argument("--sync-ips", action="store_true", help="Save only verified Hue integration address changes")
    actions.add_argument("--refresh-names", action="store_true", help="Sync verified IPs and cache Hue Bridge names")
    actions.add_argument("--rename", action="store_true", help="Save a local alias or resume using the Hue name")
    actions.add_argument("--remove", action="store_true", help="Forget a local bridge with a confirmed target")
    actions.add_argument("--list", action="store_true", help="List registered bridges without keys")
    actions.add_argument("--areas", action="store_true", help="Find MotionAware entities on saved bridges")
    actions.add_argument("--register", metavar="IP", help="Identify and add a new bridge by IP")
    actions.add_argument("--read", action="store_true", help="Read the selected motion sensor")
    actions.add_argument("--read-schedule", action="store_true",
                         help="Read existing physical or MotionAware time slots without changing Hue")
    actions.add_argument("--set-timeslot", action="store_true",
                         help="Verify and change one existing start using slot, revision and start_time")
    actions.add_argument("--set", metavar="LEVEL", help="Write a supported level and verify it")
    actions.add_argument("--verify-set", action="store_true", help="Check a pending physical change with GETs only")
    parser.add_argument("--physical-api", choices=("auto", "v1"), default="auto",
                        help="Prefer V2 or explicitly use legacy V1 for physical sensitivity")
    args = parser.parse_args(argv)
    if args.renew is not None and args.register is None:
        parser.error("--renew requires --register")
    entity = None
    try:
        bridges = load_bridges()
        if args.diagnose:
            return diagnose(bridges)
        if args.list:
            result = public_bridges(bridges)
        elif args.areas:
            result = discover_areas(bridges)
        elif args.remove:
            result = remove_bridge(bridges, args.target_b64 or "")
        elif args.sync_ips:
            _, result = sync_ips(bridges)
        elif args.refresh_names or args.rename:
            result = update_names(bridges, (args.target_b64 or "") if args.rename else None)
        elif args.register is not None:
            candidates = registration_candidates(args.target_b64 or "")
            result = register(bridges, candidates, args.register, args.renew, args.physical_api)
        else:
            target = parse_target(args.target_b64 or "")
            if args.read_schedule or args.set_timeslot:
                entity = target["entity"]
                fields = {"entity", "entry", "area" if target.get("area") else "mac"}
                if args.set_timeslot:
                    fields.update(("slot", "revision", "start_time"))
                if set(target) != fields:
                    raise ScheduleError("Unexpected schedule target fields.")
            bridge = bridges.get(target["entry"])
            if bridge is None:
                raise BridgeError("Register the selected sensor's bridge first.")
            if args.read_schedule or args.set_timeslot:
                result = set_timeslot(bridge, target) if args.set_timeslot else read_schedule(bridge, target)
                result.update(source_entity=entity, hub=display_names(bridges)[target["entry"]])
            elif args.read:
                result = read_sensor(bridge, target, args.physical_api)
                result["hub"] = display_names(bridges)[target["entry"]]
            else:
                if args.verify_set:
                    revision = target.get("verification")
                    if target.get("area") or not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{64}", revision):
                        raise BridgeError("Missing or invalid physical sensitivity verification.")
                    updated = verify_sensitivity(bridge, target, args.physical_api, revision)
                else:
                    updated = set_sensitivity(bridge, target, args.set, args.physical_api)
                result = {"sensitivity": updated["sensitivity"], "level": updated["level"],
                          "status": updated.get("sensitivity_status", "set")}
                if "verification" in updated:
                    result["verification"] = updated["verification"]
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except ScheduleError as error:
        print(json.dumps(dict(status=error.status, source_entity=entity, error=str(error), timeslots=[])))
        return 1
    except BridgeError as error:
        message = str(error)
    except (OSError, ValueError, http.client.HTTPException):
        message = "Check the Hue Bridge connection and private registration file."
    if args.read_schedule or args.set_timeslot:
        print(json.dumps(dict(status="unavailable", source_entity=entity, timeslots=[],
                              error="Check the Hue entity, bridge connection and registration.")))
        return 1
    if args.read:
        # Clear old attributes even when the bridge is offline or not yet paired.
        print(json.dumps({"device_id": "unknown", "error": message}))
        return 0
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
