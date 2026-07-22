import threading
import time

from aidog_sdk import ANGLE_MAX_DEG, Action, AiDog


class FakeBle:
    def __init__(self):
        self.sent = []
        self.json_sent = []

    def send_data(self, mode, data):
        self.sent.append((mode, data))

    def send_control_json(self, payload):
        self.json_sent.append(dict(payload))


def make_dog():
    dog = AiDog(auto_edu=False)
    dog._ble.shutdown()
    dog._ble = FakeBle()
    return dog


def test_send_interaction_normal_action_sends_typed_edu_command():
    dog = make_dog()

    dog.send_interaction(int(Action.SIT_DOWN))

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {"edu": True, "cmd": "interaction", "value": int(Action.SIT_DOWN)}
    ]


def test_send_interaction_count_param_uses_typed_param():
    dog = make_dog()

    dog.send_interaction(int(Action.SHAKE_HAND), 3)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {"edu": True, "cmd": "interaction", "value": int(Action.SHAKE_HAND), "param": 3}
    ]


def test_send_interaction_angle_param_uses_typed_u16_value():
    dog = make_dog()

    dog.send_interaction(int(Action.LEFT_ANGLE_INTERACTION), 300)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.LEFT_ANGLE_INTERACTION),
            "param": 300,
        }
    ]


def test_send_interaction_angle_param_allows_multiturn_value():
    dog = make_dog()

    dog.send_interaction(int(Action.RIGHT_ANGLE_INTERACTION), 720)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.RIGHT_ANGLE_INTERACTION),
            "param": 720,
        }
    ]


def test_send_interaction_angle_param_clamps_to_max():
    dog = make_dog()

    dog.send_interaction(int(Action.LEFT_ANGLE_INTERACTION), 2000)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.LEFT_ANGLE_INTERACTION),
            "param": ANGLE_MAX_DEG,
        }
    ]


def test_send_interaction_angle_zero_uses_default_90():
    dog = make_dog()

    dog.send_interaction(int(Action.LEFT_ANGLE_INTERACTION), 0)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.LEFT_ANGLE_INTERACTION),
            "param": 90,
        }
    ]


def test_perform_action_angle_keeps_360_as_full_rotation():
    dog = make_dog()
    dog.feed_sensor_stream_json('{"imu":{"yaw":0,"pitch":0,"roll":0}}')
    final_yaw_sent = threading.Event()

    def feed_yaw_progress():
        time.sleep(0.08)
        dog.feed_sensor_stream_json('{"imu":{"yaw":0,"pitch":0,"roll":0}}')
        time.sleep(0.08)
        dog.feed_sensor_stream_json('{"imu":{"yaw":90000,"pitch":0,"roll":0}}')
        time.sleep(0.2)
        final_yaw_sent.set()
        dog.feed_sensor_stream_json('{"imu":{"yaw":357000,"pitch":0,"roll":0}}')

    feeder = threading.Thread(target=feed_yaw_progress)
    feeder.start()

    ok = dog.perform_action(
        Action.LEFT_ANGLE_INTERACTION,
        angle=360,
        timeout_s=2.0,
    )
    returned_after_final_yaw = final_yaw_sent.is_set()
    feeder.join()

    assert ok is True
    assert returned_after_final_yaw is True
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.LEFT_ANGLE_INTERACTION),
            "param": 360,
        },
        {"edu": True, "cmd": "stop", "gait": 1},
        {"edu": True, "cmd": "interaction", "value": int(Action.STOP_INTERACTION)},
    ]


def test_perform_action_angle_clamps_completion_target_to_1080():
    dog = make_dog()
    dog.feed_sensor_stream_json('{"imu":{"yaw":0,"pitch":0,"roll":0}}')

    def feed_yaw_progress():
        time.sleep(0.08)
        dog.feed_sensor_stream_json('{"imu":{"yaw":0,"pitch":0,"roll":0}}')
        time.sleep(0.08)
        dog.feed_sensor_stream_json('{"imu":{"yaw":1078000,"pitch":0,"roll":0}}')

    feeder = threading.Thread(target=feed_yaw_progress)
    feeder.start()

    ok = dog.perform_action(
        Action.RIGHT_ANGLE_INTERACTION,
        angle=2000,
        timeout_s=2.0,
    )
    feeder.join()

    assert ok is True
    assert dog._ble.json_sent == [
        {
            "edu": True,
            "cmd": "interaction",
            "value": int(Action.RIGHT_ANGLE_INTERACTION),
            "param": ANGLE_MAX_DEG,
        },
        {"edu": True, "cmd": "stop", "gait": 1},
        {"edu": True, "cmd": "interaction", "value": int(Action.STOP_INTERACTION)},
    ]


def test_set_volume_sends_typed_edu_command():
    dog = make_dog()

    dog.set_volume(3)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {"edu": True, "cmd": "volume", "value": 3}
    ]
