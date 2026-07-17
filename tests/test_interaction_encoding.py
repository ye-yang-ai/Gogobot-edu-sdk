from aidog_sdk import Action, AiDog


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


def test_set_volume_sends_typed_edu_command():
    dog = make_dog()

    dog.set_volume(3)

    assert dog._ble.sent == []
    assert dog._ble.json_sent == [
        {"edu": True, "cmd": "volume", "value": 3}
    ]
