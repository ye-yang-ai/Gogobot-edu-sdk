import struct

from aidog_sdk import MODE_ROBOT_ADJUST, AiDog


class FakeBle:
    def __init__(self):
        self.sent = []

    def send_data(self, mode, data):
        self.sent.append((mode, data))


def make_dog():
    dog = AiDog(auto_edu=False)
    dog._ble.shutdown()
    dog._ble = FakeBle()
    return dog


def test_robot_adjust_defaults_to_ble_raw_control():
    dog = make_dog()

    dog.syn_foot_adjust([("foot_0_x", 12.5)], duration_ms=300)

    assert len(dog._ble.sent) == 1
    mode, data = dog._ble.sent[0]
    assert mode == MODE_ROBOT_ADJUST
    assert data[:4] == [0x02, 0x01, 0x2C, 0x01]
    assert struct.unpack("<f", bytes(data[4:8]))[0] == 12.5


def test_robot_adjust_basic_and_default_pose_use_ble_raw_control():
    dog = make_dog()

    dog.request_basic_mode()
    dog.default_pose_output(0.0, 0.0, 5.0, 110.0)

    assert [item[0] for item in dog._ble.sent] == [MODE_ROBOT_ADJUST, MODE_ROBOT_ADJUST]
    assert dog._ble.sent[0][1] == [0x04, 0, 0, 0]
    assert dog._ble.sent[1][1][0] == 0x05
    assert struct.unpack("<ffff", bytes(dog._ble.sent[1][1][1:17])) == (
        0.0,
        0.0,
        5.0,
        110.0,
    )


def test_send_raw_rejects_robot_adjust_over_ws():
    dog = make_dog()

    class FakeWsControl:
        def send_control_raw(self, *args, **kwargs):
            raise AssertionError("robot adjustment must not be sent over WS control_raw")

    dog.attach_ws_control(FakeWsControl())
    try:
        dog.send_raw(MODE_ROBOT_ADJUST, [0x04, 0, 0, 0], transport="ws")
    except ValueError as exc:
        assert "BLE-only" in str(exc)
    else:
        raise AssertionError("expected robot adjustment over WS to be rejected")
