"""Restricted remote-access gateway enforcing NIST SP 800-82 Rev. 3 controls."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, Optional, Set, Tuple

from src.comms.schemas import CommandMessage


@dataclass(frozen=True)
class GatewayPolicy:
    """Allowlist, safe-setpoint bounds, and rate-limiting rules for remote access."""

    allowed_sources: Tuple[str, ...] = ("remote_maint",)
    allowed_cmd_types: Tuple[str, ...] = ("SET_SETPOINT",)
    zone_setpoint_bounds: Optional[Dict[str, Tuple[float, float]]] = None
    max_requests_per_window: int = 5
    window_seconds: float = 5.0


DEFAULT_ZONE_BOUNDS: Dict[str, Tuple[float, float]] = {
    "chilled_dairy": (0.0, 5.0),
    "frozen_meat": (-22.0, -15.0),
    "fresh_produce": (1.0, 7.0),
}


class RestrictedRemoteGateway:
    """Validates, rate-limits, and filters remote commands before OT forwarding."""

    def __init__(self, policy: Optional[GatewayPolicy] = None) -> None:
        self.policy = policy or GatewayPolicy(zone_setpoint_bounds=DEFAULT_ZONE_BOUNDS)
        self._allowed_sources: Set[str] = set(self.policy.allowed_sources)
        self._allowed_cmds: Set[str] = set(self.policy.allowed_cmd_types)
        self._bounds: Dict[str, Tuple[float, float]] = (
            self.policy.zone_setpoint_bounds or DEFAULT_ZONE_BOUNDS
        )
        self._request_history: Dict[str, Deque[float]] = defaultdict(deque)

    def evaluate_request(self, cmd: CommandMessage) -> Tuple[bool, str]:
        """Return (allowed, reason) for an incoming remote command."""
        if cmd.source_id not in self._allowed_sources:
            return False, f"unauthorized_source:{cmd.source_id}"

        # Sliding-window rate limit
        history = self._request_history[cmd.source_id]
        cutoff = cmd.ts - self.policy.window_seconds
        while history and history[0] < cutoff:
            history.popleft()
        if len(history) >= self.policy.max_requests_per_window:
            return False, "rate_limit_exceeded"
        history.append(cmd.ts)

        if cmd.cmd_type not in self._allowed_cmds:
            return False, f"disallowed_cmd_type:{cmd.cmd_type}"

        if cmd.zone_id not in self._bounds:
            return False, f"unknown_zone:{cmd.zone_id}"

        if cmd.cmd_type == "SET_SETPOINT":
            try:
                val = float(cmd.value)
            except (TypeError, ValueError):
                return False, "invalid_setpoint_value"
            low, high = self._bounds[cmd.zone_id]
            if not (low <= val <= high):
                return False, f"setpoint_out_of_bounds:{val}_not_in_[{low},{high}]"

        return True, "allowed_by_gateway"
