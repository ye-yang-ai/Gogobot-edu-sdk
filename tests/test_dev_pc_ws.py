import asyncio

from aidog_sdk import AiDog, DevPcWebSocketHost, ExpressionAction
from aidog_sdk.dev_pc_ws import _AckRoutingWebSocket


def test_ws_host_attaches_control_when_dog_is_provided() -> None:
    dog = AiDog(auto_edu=False)
    host = DevPcWebSocketHost(dog=dog)

    assert dog._ws_control is host

    dog.shutdown()


def test_ws_connected_callback_enters_edu_over_attached_ws() -> None:
    dog = AiDog()
    host = DevPcWebSocketHost(dog=dog)
    sent = []

    def send_edu_session(action, *, lease_ms=8000, command_id=None, timeout_s=3.0):
        sent.append((action, lease_ms, command_id, timeout_s))

    host.send_edu_session = send_edu_session
    host.wait_ack = lambda command_id, *, timeout_s=1.0: {"type": "ack", "id": command_id, "result": "accepted"}

    dog._on_ws_robot_connected()

    assert sent
    assert sent[0][0] == "enter"
    assert sent[0][2].startswith("dog-edu-")

    dog.exit_edu_mode()
    dog.shutdown()


def test_ws_high_level_control_uses_typed_edu_command() -> None:
    dog = AiDog(auto_edu=False)
    dog._ble.shutdown()
    sent = []
    ack_timeouts = []

    class FakeWsControl:
        def send_edu_command(self, cmd, payload=None, *, command_id=None, timeout_s=3.0):
            sent.append((cmd, dict(payload or {}), command_id, timeout_s))

        def wait_ack(self, command_id, *, timeout_s=1.0):
            ack_timeouts.append(timeout_s)
            return {"type": "ack", "id": command_id, "result": "accepted"}

        def send_control_raw(self, *args, **kwargs):
            raise AssertionError("high-level SDK control must not use control_raw")

    dog.attach_ws_control(FakeWsControl())
    dog.send_expression(ExpressionAction.HAPPY_01, transport="ws")

    assert sent
    assert sent[0][0] == "expression"
    assert sent[0][1]["edu"] is True
    assert sent[0][1]["cmd"] == "expression"
    assert sent[0][1]["value"] == int(ExpressionAction.HAPPY_01)
    assert sent[0][2].startswith("dog-edu-cmd-")
    assert ack_timeouts == [4.0]


def test_ws_volume_uses_typed_edu_command() -> None:
    dog = AiDog(auto_edu=False)
    dog._ble.shutdown()
    sent = []

    class FakeWsControl:
        def send_edu_command(self, cmd, payload=None, *, command_id=None, timeout_s=3.0):
            sent.append((cmd, dict(payload or {}), command_id, timeout_s))

        def wait_ack(self, command_id, *, timeout_s=1.0):
            return {"type": "ack", "id": command_id, "result": "accepted"}

        def send_config_json(self, *args, **kwargs):
            raise AssertionError("set_volume must not use config_json")

        def send_control_raw(self, *args, **kwargs):
            raise AssertionError("set_volume must not use control_raw")

    dog.attach_ws_control(FakeWsControl())
    dog.set_volume(4, transport="ws")

    assert sent
    assert sent[0][0] == "volume"
    assert sent[0][1] == {"edu": True, "cmd": "volume", "value": 4}
    assert sent[0][2].startswith("dog-edu-cmd-")


def test_ws_sensor_stream_uses_typed_command() -> None:
    dog = AiDog(auto_edu=False)
    dog._ble.shutdown()
    sent = []

    class FakeWsControl:
        def send_sensor_stream(self, *, imu=None, tof=None, command_id=None, timeout_s=3.0):
            sent.append((imu, tof, command_id, timeout_s))

        def wait_ack(self, command_id, *, timeout_s=1.0):
            return {"type": "ack", "id": command_id, "result": "accepted"}

        def send_control_raw(self, *args, **kwargs):
            raise AssertionError("WS sensor stream control must not use control_raw")

    dog.attach_ws_control(FakeWsControl())
    dog.request_imu_stream(True, hz=25, transport="ws")
    dog.request_tof_stream(False, hz=0, transport="ws")

    assert sent[0][0] == {"enable": True, "hz": 25}
    assert sent[0][1] is None
    assert sent[0][2].startswith("dog-sensor-imu-")
    assert sent[1][0] is None
    assert sent[1][1] == {"enable": False, "hz": 1}
    assert sent[1][2].startswith("dog-sensor-tof-")


def test_ack_routing_websocket_keeps_ack_from_custom_handler() -> None:
    async def run_case() -> None:
        messages = iter([
            '{"type":"ack","id":"cmd-1","result":"accepted"}',
            '{"imu":{"yaw_deg":1}}',
        ])
        recorded = []

        class FakeWebSocket:
            def __aiter__(self):
                return self

            async def __anext__(self):
                try:
                    return next(messages)
                except StopIteration:
                    raise StopAsyncIteration

            async def send(self, message):
                return None

        def record_ack(message: str) -> bool:
            if '"type":"ack"' not in message:
                return False
            recorded.append(message)
            return True

        wrapped = _AckRoutingWebSocket(FakeWebSocket(), record_ack)

        assert await wrapped.__anext__() == '{"imu":{"yaw_deg":1}}'
        assert recorded == ['{"type":"ack","id":"cmd-1","result":"accepted"}']

    asyncio.run(run_case())


def test_ack_routing_websocket_supports_async_iter_only_connection() -> None:
    async def run_case() -> None:
        messages = iter([
            '{"type":"ack","id":"cmd-1","result":"accepted"}',
            '{"tof":{"front_mm":123}}',
        ])
        recorded = []

        class FakeIterator:
            async def __anext__(self):
                try:
                    return next(messages)
                except StopIteration:
                    raise StopAsyncIteration

        class FakeServerConnection:
            def __aiter__(self):
                return FakeIterator()

            async def send(self, message):
                return None

        def record_ack(message: str) -> bool:
            if '"type":"ack"' not in message:
                return False
            recorded.append(message)
            return True

        wrapped = _AckRoutingWebSocket(FakeServerConnection(), record_ack)

        assert await wrapped.__anext__() == '{"tof":{"front_mm":123}}'
        assert recorded == ['{"type":"ack","id":"cmd-1","result":"accepted"}']

    asyncio.run(run_case())
