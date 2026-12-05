"""Unit and integration tests for MQTT comms, auth, ACLs, gateway, and Docker configs."""

from __future__ import annotations

from pathlib import Path
import yaml

from src.comms.bus import InProcessMessageBus
from src.comms.schemas import CommandMessage, command_topic, telemetry_topic
from src.security.auth import DEFAULT_IDENTITIES, authenticate_client, is_topic_allowed
from src.security.gateway import RestrictedRemoteGateway


def test_baseline_allows_anonymous_publish_and_subscribe() -> None:
    bus = InProcessMessageBus(enforce_auth=False, segmented=False)
    received = []

    ok_ctrl, _ = bus.connect_client("controller", source_zone="ot_field_net", ts=1.0)
    assert ok_ctrl
    ok_sub, _ = bus.subscribe("controller", "supermarket/zone/+/command", lambda t, p: received.append((t, p)), ts=1.0)
    assert ok_sub

    ok_anon, _ = bus.connect_client("rogue_client", source_zone="remote_it_net", ts=2.0)
    assert ok_anon
    cmd = CommandMessage(zone_id="frozen_meat", cmd_type="SET_SETPOINT", value=6.0, source_id="rogue_client", ts=2.0)
    ok_pub, _ = bus.publish("rogue_client", command_topic("frozen_meat"), cmd.to_json(), ts=2.0)
    assert ok_pub
    assert len(received) == 1


def test_auth_and_acl_enforcement() -> None:
    bus = InProcessMessageBus(enforce_auth=True, segmented=True)

    # Missing or invalid credentials rejected
    ok_bad, reason = bus.connect_client("rogue", username="sensor_dairy", password="wrong", source_zone="ot_field_net", ts=1.0)
    assert not ok_bad
    assert reason == "invalid_or_missing_credentials"

    # Valid sensor can publish telemetry, cannot publish command
    dairy = DEFAULT_IDENTITIES["sensor_chilled_dairy"]
    ok_sensor, _ = bus.connect_client(dairy.client_id, dairy.username, dairy.password, source_zone=dairy.network_zone, ts=2.0)
    assert ok_sensor

    ok_tel, _ = bus.publish(dairy.client_id, telemetry_topic("chilled_dairy"), '{"temp_c": 2.1}', ts=2.1)
    assert ok_tel

    ok_cmd, reason_cmd = bus.publish(dairy.client_id, command_topic("chilled_dairy"), '{"cmd_type": "SET_COMPRESSOR"}', ts=2.2)
    assert not ok_cmd
    assert reason_cmd == "publish_acl_denied"

    # Remote maintenance role cannot publish directly to command topic
    assert is_topic_allowed("remote_maint", "subscribe", "supermarket/zone/+/telemetry")
    assert not is_topic_allowed("remote_maint", "publish", "supermarket/zone/frozen_meat/command")
    assert authenticate_client("controller", "ctrl_secret_04") is not None


def test_segmented_remote_gateway_controls() -> None:
    bus = InProcessMessageBus(enforce_auth=True, segmented=True, gateway=RestrictedRemoteGateway())
    received = []

    ctrl = DEFAULT_IDENTITIES["controller"]
    bus.connect_client(ctrl.client_id, ctrl.username, ctrl.password, source_zone=ctrl.network_zone, ts=1.0)
    bus.subscribe(ctrl.client_id, "supermarket/zone/+/command", lambda t, p: received.append((t, p)), ts=1.0)

    # 1. Untrusted source blocked by gateway
    bad_src = CommandMessage(zone_id="frozen_meat", cmd_type="SET_SETPOINT", value=-19.0, source_id="rogue_remote", ts=2.0)
    ok, reason = bus.submit_remote_command(bad_src)
    assert not ok
    assert "unauthorized_source" in reason

    # 2. Disallowed command type (SET_COMPRESSOR) blocked by gateway
    bad_cmd = CommandMessage(zone_id="frozen_meat", cmd_type="SET_COMPRESSOR", value=False, source_id="remote_maint", ts=3.0)
    ok, reason = bus.submit_remote_command(bad_cmd)
    assert not ok
    assert "disallowed_cmd_type" in reason

    # 3. Out-of-bounds setpoint blocked by gateway
    bad_sp = CommandMessage(zone_id="frozen_meat", cmd_type="SET_SETPOINT", value=6.0, source_id="remote_maint", ts=4.0)
    ok, reason = bus.submit_remote_command(bad_sp)
    assert not ok
    assert "setpoint_out_of_bounds" in reason

    # 4. Valid in-bounds setpoint from remote_maint allowed and forwarded
    good_sp = CommandMessage(zone_id="frozen_meat", cmd_type="SET_SETPOINT", value=-19.0, source_id="remote_maint", ts=5.0)
    ok, reason = bus.submit_remote_command(good_sp)
    assert ok
    assert reason == "published"
    assert len(received) == 1

    # 5. Rate limiting triggers on burst (>5 in 5s window)
    blocked_rate = False
    for i in range(6):
        burst_cmd = CommandMessage(zone_id="frozen_meat", cmd_type="SET_SETPOINT", value=-18.5, source_id="remote_maint", ts=5.1 + i * 0.1)
        ok_b, reason_b = bus.submit_remote_command(burst_cmd)
        if not ok_b and reason_b == "rate_limit_exceeded":
            blocked_rate = True
            break
    assert blocked_rate


def test_docker_and_mosquitto_configs_present_and_consistent() -> None:
    compose = yaml.safe_load(Path("docker/docker-compose.yml").read_text(encoding="utf-8"))
    nets = compose["networks"]
    assert nets["ot_field_net"]["internal"] is True
    assert nets["remote_it_net"]["internal"] is True
    assert "flat_net" in nets
    assert "dmz_net" in nets
    # Hardening: mosquitto-secure must not expose host ports
    assert "ports" not in compose["services"]["mosquitto-secure"]

    expected_users = {ident.username for ident in DEFAULT_IDENTITIES.values()}
    acl_text = Path("docker/mosquitto/acl.conf").read_text(encoding="utf-8")
    acl_users = {
        line.split(maxsplit=1)[1]
        for line in acl_text.splitlines()
        if line.strip().startswith("user ")
    }
    assert expected_users == acl_users

    # Password hashes are local-only and intentionally absent from Git.
    # Validate their shape when a developer has generated the optional file.
    passwd_path = Path("docker/mosquitto/passwd")
    if passwd_path.exists():
        passwd_lines = passwd_path.read_text(encoding="utf-8").splitlines()
        users_in_passwd = {line.split(":", 1)[0] for line in passwd_lines if line.strip()}
        assert expected_users == users_in_passwd
        assert all(":$7$" in line for line in passwd_lines if line.strip())
    else:
        gitignore = Path(".gitignore").read_text(encoding="utf-8")
        assert "docker/mosquitto/passwd" in gitignore
        secure_conf = Path("docker/mosquitto/mosquitto_secure.conf").read_text(encoding="utf-8")
        assert "password_file /mosquitto/config/passwd" in secure_conf
