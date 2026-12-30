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


def test_swipe_lockout_suppresses_second_swipe_within_300_ms():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(101) == ["swipe_left"]
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(50)
    assert proc.process_events(102) == []          # inside 300 ms swipe lockout
    clock.advance(250)
    assert proc.process_events(100) == []
    clock.advance(10)
    assert proc.process_events(102) == ["swipe_right"]


def test_slow_swipe_repeats_collapse_to_one():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    events = []
    for code in (101, 101, 100, 101, 101):
        events.extend(proc.process_events(code))
        clock.advance(40)
    assert events == ["swipe_left"]


def test_two_swipes_more_than_300_ms_apart_both_fire():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(101) == ["swipe_left"]
    clock.advance(301)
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
    assert proc.process_events(100) == []          # idle starts the release window
    clock.advance(100)
    assert proc.process_events(100) == ["drop"]


def test_short_hold_dropout_keeps_hold():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(110) == ["drag_index"]
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(50)
    assert proc.process_events(110) == []          # non-idle cancels the release
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(50)
    assert proc.process_events(100) == []          # still under 100 ms of idle
    clock.advance(50)
    assert proc.process_events(100) == ["drop"]


def test_hold_releases_after_100_ms_idle():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(111) == ["drag_middle"]
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(100)
    assert proc.process_events(100) == ["drop"]


def test_fist_hold_begin_and_end():
    clock = Clock()
    proc = GesturePostprocessor(clock=clock)
    assert proc.process_events(114) == ["fist_begin"]
    clock.advance(10)
    assert proc.process_events(114) == []
    clock.advance(10)
    assert proc.process_events(100) == []
    clock.advance(100)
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


def test_tapsdk2_default_callback_is_raw():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, data: seen.append(data))
    sdk._deliver_air_gesture("id", [101])
    sdk._deliver_air_gesture("id", [101])
    assert seen == [[101], [101]]


def test_tapsdk2_filtered_opt_in():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event), filtered=True)
    sdk._deliver_air_gesture("id", [101])
    sdk._deliver_air_gesture("id", [101])
    assert seen == ["swipe_left"]


def test_tapsdk2_raw_flag_keeps_original_codes():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, data: seen.append(data), raw=True)
    sdk._deliver_air_gesture("id", [101])
    sdk._deliver_air_gesture("id", [101])
    assert seen == [[101], [101]]


def test_tapsdk2_raw_wins_over_filtered():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(
        lambda ident, data: seen.append(data), raw=True, filtered=True
    )
    sdk._deliver_air_gesture("id", [101])
    assert seen == [[101]]


def test_tapsdk2_resets_processor_on_standby_and_disconnect():
    sdk = TapSDK2(client=object())
    seen = []
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event), filtered=True)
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
    sdk.register_air_gesture_events(lambda ident, event: seen.append(event), filtered=True)
    sdk._deliver_air_gesture("id", [110])

    async def fake_write(write_value):
        return None

    sdk._write_tap_gatt_char = fake_write
    asyncio.run(sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE))
    sdk._deliver_air_gesture("id", [110])
    assert seen == ["drag_index", "drag_index"]
