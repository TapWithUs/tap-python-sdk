import asyncio

from tapsdk.enumerations import ModelTypes
from tapsdk.gesture_postprocessor import GesturePostprocessor
from tapsdk.parsers import IncCommandType, PAYLOAD_START_INDEX
from tapsdk.tap2 import TapSDK2


class Clock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, ms):
        self.t += ms


def _feed(proc, codes, clock, gap_ms=10):
    events = []
    for code in codes:
        events.extend(proc.process_events(code))
        clock.advance(gap_ms)
    return events


def _standby_packet(is_standby):
    payload = bytearray(PAYLOAD_START_INDEX + 1)
    payload[0] = IncCommandType.STANDBY_STATE
    payload[PAYLOAD_START_INDEX] = 1 if is_standby else 0
    return payload


def test_repeated_swipe_emits_once():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert _feed(proc, [101, 101, 101], clock) == ["swipe_left"]


def test_new_swipe_needs_idle_and_cooldown():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(101) == ["swipe_left"]
    clock.advance(10)
    assert proc.process_events(102) == []          # no idle between swipes
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(50)
    assert proc.process_events(102) == []          # still inside 200 ms cooldown
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(200)
    assert proc.process_events(102) == ["swipe_right"]


def test_short_pinch_is_click():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(105) == ["click_index"]
    clock.advance(10)
    assert proc.process_events(105) == []


def test_hold_emits_one_drag_then_drop():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(110) == ["drag_index"]
    clock.advance(10)
    assert proc.process_events(110) == []
    clock.advance(10)
    assert proc.process_events(101) == []          # swipe ignored during hold
    clock.advance(10)
    assert proc.process_events(100) == ["drop"]


def test_fist_hold_begin_and_end():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(114) == ["fist_begin"]
    clock.advance(10)
    assert proc.process_events(114) == []
    clock.advance(10)
    assert proc.process_events(100) == ["fist_end"]


def test_short_fist_emits_nothing():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(109) == []
    clock.advance(250)
    assert proc.process_events(100) == []
    clock.advance(10)
    assert proc.process_events(101) == ["swipe_left"]


def test_unknown_code_emits_nothing():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(99) == []
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(250)
    assert proc.process_events(101) == ["swipe_left"]


def test_reset_clears_hold():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(110) == ["drag_index"]
    proc.reset()
    clock.advance(10)
    assert proc.process_events(110) == ["drag_index"]


def test_double_aggregation_off_by_default():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.aggregated_doubles is False
    assert proc.process_events(105) == ["click_index"]


def test_tapsdk2_default_callback_is_processed():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event))
    sdk._deliver_air_gesture("id", [101])
    sdk._deliver_air_gesture("id", [101])
    assert seen == ["swipe_left"]


def test_tapsdk2_raw_opt_out():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, data: seen.append(data), raw=True)
    sdk._deliver_air_gesture("id", [101])
    sdk._deliver_air_gesture("id", [101])
    assert seen == [[101], [101]]


def test_tapsdk2_resets_processor_on_standby_and_disconnect():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event))
    sdk._deliver_air_gesture("id", [110])
    sdk.on_inc_msg("id", _standby_packet(True))
    sdk._deliver_air_gesture("id", [110])
    assert seen == ["drag_index", "drag_index"]

    sdk._handle_disconnect(object())
    sdk._deliver_air_gesture("id", [110])
    assert seen == ["drag_index", "drag_index", "drag_index"]


def test_tapsdk2_resets_processor_on_model_switch():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event))
    sdk._deliver_air_gesture("id", [110])

    async def fake_write(write_value):
        return None

    sdk._write_tap_gatt_char = fake_write
    asyncio.run(sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE))
    sdk._deliver_air_gesture("id", [110])
    assert seen == ["drag_index", "drag_index"]
