"""Device authentication, role definitions, and MQTT topic ACL policy."""

from __future__ import annotations

import base64
import hashlib
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class DeviceIdentity:
    """Registered client identity and role."""

    client_id: str
    username: str
    password: str
    role: str  # sensor | controller | hmi_local | remote_maint
    network_zone: str  # ot_field_net | dmz_net | remote_it_net


DEFAULT_IDENTITIES: Dict[str, DeviceIdentity] = {
    "sensor_chilled_dairy": DeviceIdentity(
        client_id="sensor_chilled_dairy",
        username="sensor_dairy",
        password="dairy_secret_01",
        role="sensor",
        network_zone="ot_field_net",
    ),
    "sensor_frozen_meat": DeviceIdentity(
        client_id="sensor_frozen_meat",
        username="sensor_frozen",
        password="frozen_secret_02",
        role="sensor",
        network_zone="ot_field_net",
    ),
    "sensor_fresh_produce": DeviceIdentity(
        client_id="sensor_fresh_produce",
        username="sensor_produce",
        password="produce_secret_03",
        role="sensor",
        network_zone="ot_field_net",
    ),
    "controller": DeviceIdentity(
        client_id="controller",
        username="controller",
        password="ctrl_secret_04",
        role="controller",
        network_zone="ot_field_net",
    ),
    "hmi_local": DeviceIdentity(
        client_id="hmi_local",
        username="hmi_local",
        password="hmi_secret_05",
        role="hmi_local",
        network_zone="dmz_net",
    ),
    "remote_maint": DeviceIdentity(
        client_id="remote_maint",
        username="remote_maint",
        password="remote_secret_06",
        role="remote_maint",
        network_zone="remote_it_net",
    ),
}


def _topic_matches(pattern: str, topic: str) -> bool:
    """Match MQTT '+' single-level and '#' multi-level wildcards."""
    pat_parts = pattern.split("/")
    top_parts = topic.split("/")

    for idx, p in enumerate(pat_parts):
        if p == "#":
            return True
        if idx >= len(top_parts):
            return False
        if p != "+" and p != top_parts[idx]:
            return False
    return len(pat_parts) == len(top_parts)


# Role -> (publish_patterns, subscribe_patterns)
ROLE_ACLS: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "sensor": (
        ("supermarket/zone/+/telemetry",),
        (),
    ),
    "controller": (
        ("supermarket/zone/+/telemetry", "supermarket/system/audit"),
        ("supermarket/zone/+/command",),
    ),
    "hmi_local": (
        ("supermarket/zone/+/command",),
        ("supermarket/zone/+/telemetry", "supermarket/system/audit"),
    ),
    "remote_maint": (
        (),  # Remote maintenance cannot publish directly to OT command topics
        ("supermarket/zone/+/telemetry",),
    ),
    "gateway": (
        ("supermarket/zone/+/command", "supermarket/system/audit"),
        ("supermarket/zone/+/telemetry",),
    ),
}


def authenticate_client(
    username: Optional[str],
    password: Optional[str],
    identities: Dict[str, DeviceIdentity] = DEFAULT_IDENTITIES,
) -> Optional[DeviceIdentity]:
    """Return matching DeviceIdentity if credentials are valid, else None."""
    if not username or not password:
        return None
    for identity in identities.values():
        if identity.username == username and identity.password == password:
            return identity
    return None


def is_topic_allowed(role: str, action: str, topic: str) -> bool:
    """Check whether a role is permitted to publish or subscribe to a topic."""
    if role not in ROLE_ACLS:
        return False
    pub_patterns, sub_patterns = ROLE_ACLS[role]
    patterns = pub_patterns if action == "publish" else sub_patterns
    return any(_topic_matches(pat, topic) for pat in patterns)


def generate_mosquitto_passwd_lines(
    identities: Dict[str, DeviceIdentity] = DEFAULT_IDENTITIES,
    iterations: int = 101,
) -> List[str]:
    """Generate Mosquitto 2.x PBKDF2-SHA512 ($7$) password file lines."""
    lines: List[str] = []
    seen_users = set()
    for identity in identities.values():
        if identity.username in seen_users:
            continue
        seen_users.add(identity.username)
        salt = os.urandom(12)
        digest = hashlib.pbkdf2_hmac(
            "sha512",
            identity.password.encode("utf-8"),
            salt,
            iterations,
        )
        salt_b64 = base64.b64encode(salt).decode("ascii")
        hash_b64 = base64.b64encode(digest).decode("ascii")
        lines.append(f"{identity.username}:$7${iterations}${salt_b64}${hash_b64}")
    return lines

