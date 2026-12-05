"""MQTT topic conventions, message schemas, and network event records."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict


def telemetry_topic(zone_id: str) -> str:
    return f"supermarket/zone/{zone_id}/telemetry"


def command_topic(zone_id: str) -> str:
    return f"supermarket/zone/{zone_id}/command"


def audit_topic() -> str:
    return "supermarket/system/audit"


@dataclass
class CommandMessage:
    """Control command sent to a refrigeration zone controller."""

    zone_id: str
    cmd_type: str
    value: Any
    source_id: str
    ts: float

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, payload: str) -> "CommandMessage":
        data = json.loads(payload)
        return cls(**data)


@dataclass
class NetworkEvent:
    """Structured network/broker event for auditing and anomaly detection."""

    ts: float
    client_id: str
    role: str
    source_zone: str
    action: str  # connect | publish | subscribe | auth_failure | acl_denial | network_blocked
    topic: str
    allowed: bool
    reason: str
    payload_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def now_ts() -> float:
    return time.time()
