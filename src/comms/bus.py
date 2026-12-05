"""In-process MQTT fallback bus and real Paho-MQTT broker client."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

import paho.mqtt.client as mqtt

from src.comms.schemas import CommandMessage, NetworkEvent, command_topic, now_ts
from src.security.auth import (
    DEFAULT_IDENTITIES,
    DeviceIdentity,
    _topic_matches,
    authenticate_client,
    is_topic_allowed,
)
from src.security.gateway import RestrictedRemoteGateway

MessageCallback = Callable[[str, str], None]


@dataclass
class _ConnectedSession:
    client_id: str
    role: str
    source_zone: str
    authenticated: bool


class InProcessMessageBus:
    """Pure-Python MQTT-compatible bus for deterministic tests without Docker."""

    def __init__(
        self,
        enforce_auth: bool = False,
        segmented: bool = False,
        gateway: Optional[RestrictedRemoteGateway] = None,
        identities: Dict[str, DeviceIdentity] = DEFAULT_IDENTITIES,
    ) -> None:
        self.enforce_auth = enforce_auth
        self.segmented = segmented
        self.gateway = gateway or RestrictedRemoteGateway()
        self.identities = identities

        self._sessions: Dict[str, _ConnectedSession] = {}
        self._subscriptions: List[Tuple[str, str, MessageCallback]] = []
        self.events: List[NetworkEvent] = []

    def connect_client(
        self,
        client_id: str,
        username: Optional[str] = None,
        password: Optional[str] = None,
        source_zone: str = "ot_field_net",
        ts: Optional[float] = None,
    ) -> Tuple[bool, str]:
        event_ts = now_ts() if ts is None else ts

        if self.segmented and source_zone == "remote_it_net":
            # In segmented mode, remote_it_net clients must use the DMZ gateway,
            # not connect directly to the OT/DMZ broker as an OT node.
            if username is None:
                self.events.append(
                    NetworkEvent(
                        ts=event_ts,
                        client_id=client_id,
                        role="unknown",
                        source_zone=source_zone,
                        action="network_blocked",
                        topic="",
                        allowed=False,
                        reason="direct_remote_to_ot_blocked",
                    )
                )
                return False, "direct_remote_to_ot_blocked"

        if self.enforce_auth:
            identity = authenticate_client(username, password, self.identities)
            if identity is None:
                self.events.append(
                    NetworkEvent(
                        ts=event_ts,
                        client_id=client_id,
                        role="unknown",
                        source_zone=source_zone,
                        action="auth_failure",
                        topic="",
                        allowed=False,
                        reason="invalid_or_missing_credentials",
                    )
                )
                return False, "invalid_or_missing_credentials"
            session = _ConnectedSession(
                client_id=client_id,
                role=identity.role,
                source_zone=source_zone,
                authenticated=True,
            )
        else:
            # Baseline: anonymous connections allowed; infer role if known else generic
            known = self.identities.get(client_id)
            role = known.role if known else "anonymous"
            session = _ConnectedSession(
                client_id=client_id,
                role=role,
                source_zone=source_zone,
                authenticated=False,
            )

        self._sessions[client_id] = session
        self.events.append(
            NetworkEvent(
                ts=event_ts,
                client_id=client_id,
                role=session.role,
                source_zone=source_zone,
                action="connect",
                topic="",
                allowed=True,
                reason="connected",
            )
        )
        return True, "connected"

    def subscribe(
        self,
        client_id: str,
        topic_pattern: str,
        callback: MessageCallback,
        ts: Optional[float] = None,
    ) -> Tuple[bool, str]:
        event_ts = now_ts() if ts is None else ts
        session = self._sessions.get(client_id)
        if session is None:
            return False, "not_connected"

        if self.enforce_auth and not is_topic_allowed(session.role, "subscribe", topic_pattern):
            self.events.append(
                NetworkEvent(
                    ts=event_ts,
                    client_id=client_id,
                    role=session.role,
                    source_zone=session.source_zone,
                    action="acl_denial",
                    topic=topic_pattern,
                    allowed=False,
                    reason="subscribe_acl_denied",
                )
            )
            return False, "subscribe_acl_denied"

        self._subscriptions.append((client_id, topic_pattern, callback))
        self.events.append(
            NetworkEvent(
                ts=event_ts,
                client_id=client_id,
                role=session.role,
                source_zone=session.source_zone,
                action="subscribe",
                topic=topic_pattern,
                allowed=True,
                reason="subscribed",
            )
        )
        return True, "subscribed"

    def publish(
        self,
        client_id: str,
        topic: str,
        payload: str,
        ts: Optional[float] = None,
    ) -> Tuple[bool, str]:
        event_ts = now_ts() if ts is None else ts
        payload_bytes = len(payload.encode("utf-8"))
        session = self._sessions.get(client_id)

        if session is None:
            self.events.append(
                NetworkEvent(
                    ts=event_ts,
                    client_id=client_id,
                    role="unknown",
                    source_zone="unknown",
                    action="auth_failure",
                    topic=topic,
                    allowed=False,
                    reason="not_connected",
                    payload_bytes=payload_bytes,
                )
            )
            return False, "not_connected"

        if self.segmented and session.source_zone == "remote_it_net" and "/command" in topic:
            self.events.append(
                NetworkEvent(
                    ts=event_ts,
                    client_id=client_id,
                    role=session.role,
                    source_zone=session.source_zone,
                    action="network_blocked",
                    topic=topic,
                    allowed=False,
                    reason="remote_direct_command_blocked",
                    payload_bytes=payload_bytes,
                )
            )
            return False, "remote_direct_command_blocked"

        if self.enforce_auth and not is_topic_allowed(session.role, "publish", topic):
            self.events.append(
                NetworkEvent(
                    ts=event_ts,
                    client_id=client_id,
                    role=session.role,
                    source_zone=session.source_zone,
                    action="acl_denial",
                    topic=topic,
                    allowed=False,
                    reason="publish_acl_denied",
                    payload_bytes=payload_bytes,
                )
            )
            return False, "publish_acl_denied"

        self.events.append(
            NetworkEvent(
                ts=event_ts,
                client_id=client_id,
                role=session.role,
                source_zone=session.source_zone,
                action="publish",
                topic=topic,
                allowed=True,
                reason="published",
                payload_bytes=payload_bytes,
            )
        )

        for _, pattern, cb in self._subscriptions:
            if _topic_matches(pattern, topic):
                cb(topic, payload)

        return True, "published"

    def submit_remote_command(
        self,
        cmd: CommandMessage,
        ts: Optional[float] = None,
    ) -> Tuple[bool, str]:
        """Submit a remote command either directly (Baseline) or via RestrictedRemoteGateway."""
        event_ts = cmd.ts if ts is None else ts
        topic = command_topic(cmd.zone_id)
        payload = cmd.to_json()

        if not self.segmented:
            # Baseline: direct unmediated delivery if client is connected (or auto-connected)
            if cmd.source_id not in self._sessions:
                self.connect_client(cmd.source_id, source_zone="remote_it_net", ts=event_ts)
            return self.publish(cmd.source_id, topic, payload, ts=event_ts)

        allowed, reason = self.gateway.evaluate_request(cmd)
        if not allowed:
            self.events.append(
                NetworkEvent(
                    ts=event_ts,
                    client_id=cmd.source_id,
                    role="remote_maint",
                    source_zone="remote_it_net",
                    action="network_blocked",
                    topic=topic,
                    allowed=False,
                    reason=f"gateway_rejected:{reason}",
                    payload_bytes=len(payload.encode("utf-8")),
                )
            )
            return False, reason

        # Forward via gateway identity on DMZ
        if "gateway" not in self._sessions:
            self._sessions["gateway"] = _ConnectedSession(
                client_id="gateway",
                role="gateway",
                source_zone="dmz_net",
                authenticated=True,
            )
        return self.publish("gateway", topic, payload, ts=event_ts)


class PahoMqttBus:
    """Real Paho-MQTT client wrapper for connecting to Eclipse Mosquitto."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 1883,
        client_id: str = "sim_client",
        username: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        self.host = host
        self.port = port
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
        )
        if username is not None:
            self.client.username_pw_set(username=username, password=password)

        self._connected_event = threading.Event()
        self._connect_rc: Optional[int] = None
        self._callbacks: List[Tuple[str, MessageCallback]] = []

        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        self._connect_rc = int(reason_code.value) if hasattr(reason_code, "value") else int(reason_code)
        self._connected_event.set()

    def _on_message(self, client, userdata, msg) -> None:
        payload = msg.payload.decode("utf-8", errors="replace")
        for pattern, cb in self._callbacks:
            if _topic_matches(pattern, msg.topic):
                cb(msg.topic, payload)

    def connect(self, timeout_s: float = 5.0) -> Tuple[bool, int]:
        self._connected_event.clear()
        self.client.connect(self.host, self.port, keepalive=60)
        self.client.loop_start()
        if not self._connected_event.wait(timeout=timeout_s):
            self.client.loop_stop()
            return False, -1
        ok = self._connect_rc == 0
        if not ok:
            self.client.loop_stop()
        return ok, int(self._connect_rc if self._connect_rc is not None else -1)

    def subscribe(self, topic_pattern: str, callback: MessageCallback) -> None:
        self._callbacks.append((topic_pattern, callback))
        self.client.subscribe(topic_pattern, qos=1)

    def publish(self, topic: str, payload: str, qos: int = 1) -> int:
        info = self.client.publish(topic, payload, qos=qos)
        info.wait_for_publish(timeout=5.0)
        return info.rc

    def close(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()
