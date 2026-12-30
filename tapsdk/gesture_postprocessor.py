"""Filter a stream of TapSDK2 air-gesture codes into processed events.

The processor filters TapXR developer firmware and TapBand air-gesture
codes: repeated detections collapse to one event, a pinch hold latches until
idle has lasted ``HOLD_RELEASE_MS``, swipes lock out for ``SWIPE_LOCKOUT_MS``,
and a ``COOLDOWN_MS`` cooldown follows each non-hold gesture or confirmed
hold release. Double-pinch aggregation stays off.

``GesturePostprocessor.process_events`` returns zero or more event names:
``swipe_left``, ``swipe_right``, ``swipe_up``, ``swipe_down``,
``click_index``, ``click_middle``, ``click_ring``, ``click_pinky``,
``drag_index``, ``drag_middle``, ``drag_ring``, ``drag_pinky``,
``drop``, ``fist_begin``, ``fist_end``.

A short fist (code 109) produces no processed event. Enable this filter with
``register_air_gesture_events(..., filtered=True)``. The default callback
receives the original codes.
"""
import time

NONE = 100
COOLDOWN_MS = 200.0
HOLD_RELEASE_MS = 100.0
SWIPE_LOCKOUT_MS = 300.0
WINDOW_MS = 300.0
HISTORY_LEN = 10
SWIPE_CODES = {101, 102, 103, 104}

_IDX_LBL = {
    100: "NONE",
    101: "LEFT",
    102: "RIGHT",
    103: "UP",
    104: "DOWN",
    105: "AB",
    106: "AC",
    107: "AD",
    108: "AE",
    109: "FIST",
    110: "AB_HOLD",
    111: "AC_HOLD",
    112: "AD_HOLD",
    113: "AE_HOLD",
    114: "FIST_HOLD",
    115: "DOUBLE_AB",
    116: "DOUBLE_AC",
    117: "DOUBLE_AD",
    118: "DOUBLE_AE",
}
_LBL_IDX = {name: code for code, name in _IDX_LBL.items()}
_PINCHES = {"AB", "AC", "AD", "AE", "FIST"}
_HOLDS = {"AB_HOLD", "AC_HOLD", "AD_HOLD", "AE_HOLD", "FIST_HOLD"}

_CODE_TO_V2 = {
    100: "NONE",
    101: "SWIPE_LEFT",
    102: "SWIPE_RIGHT",
    103: "SWIPE_UP",
    104: "SWIPE_DOWN",
    105: "CLICK_INDEX",
    106: "CLICK_MIDDLE",
    107: "CLICK_RING",
    108: "CLICK_PINKY",
    110: "DRAG_INDEX",
    111: "DRAG_MIDDLE",
    112: "DRAG_RING",
    113: "DRAG_PINKY",
    114: "FIST",
}
_DRAGS = {"DRAG_INDEX", "DRAG_MIDDLE", "DRAG_RING", "DRAG_PINKY"}
_V2_TO_EVENT = {
    "SWIPE_LEFT": "swipe_left",
    "SWIPE_RIGHT": "swipe_right",
    "SWIPE_UP": "swipe_up",
    "SWIPE_DOWN": "swipe_down",
    "CLICK_INDEX": "click_index",
    "CLICK_MIDDLE": "click_middle",
    "CLICK_RING": "click_ring",
    "CLICK_PINKY": "click_pinky",
    "DRAG_INDEX": "drag_index",
    "DRAG_MIDDLE": "drag_middle",
    "DRAG_RING": "drag_ring",
    "DRAG_PINKY": "drag_pinky",
}


def convert_v2(current, previous):
    """Turn one filtered code step into processed event names."""
    if current == "NONE":
        if previous == "FIST":
            return ["fist_end"]
        if previous in _DRAGS:
            return ["drop"]
        return []
    if current == "FIST":
        if previous != "FIST":
            return ["fist_begin"]
        return []
    if current in ("CLICK_INDEX", "CLICK_MIDDLE", "CLICK_RING", "CLICK_PINKY"):
        return [_V2_TO_EVENT[current]]
    if current in _DRAGS:
        if previous != current:
            return [_V2_TO_EVENT[current]]
        return []
    if current in ("SWIPE_LEFT", "SWIPE_RIGHT", "SWIPE_UP", "SWIPE_DOWN"):
        if previous != current:
            return [_V2_TO_EVENT[current]]
        return []
    return []


class GesturePostprocessor:
    """Debounce TapSDK2 air-gesture class indexes and emit processed events."""

    def __init__(
        self,
        hold_debounce=True,
        aggregated_doubles=False,
        clock=None,
        hold_release_ms=HOLD_RELEASE_MS,
        swipe_lockout_ms=SWIPE_LOCKOUT_MS,
        cooldown_ms=COOLDOWN_MS,
    ):
        self.hold_debounce = hold_debounce
        self.aggregated_doubles = aggregated_doubles
        self.hold_release_ms = hold_release_ms
        self.swipe_lockout_ms = swipe_lockout_ms
        self.cooldown_ms = cooldown_ms
        self._clock = clock if clock is not None else (lambda: time.monotonic() * 1000.0)
        self.reset()

    def reset(self):
        """Clear hold, cooldown, swipe lockout, history, and pending pinch state."""
        self._history = [NONE] * HISTORY_LEN
        self._pending = None
        self._pending_at = 0.0
        self._pending_released = False
        self._hold_active = False
        self._hold_label = None
        self._hold_idle_since = None
        self._last_fired_at = None
        self._last_swipe_at = None
        self._previous_output = NONE

    def process_events(self, class_index):
        """Filter one raw code and return the processed events for this packet."""
        previous = self._previous_output
        current = self._process(int(class_index))
        self._previous_output = current
        current_v2 = _CODE_TO_V2.get(current)
        previous_v2 = _CODE_TO_V2.get(previous, "NONE")
        if current_v2 is None:
            return []
        return convert_v2(current_v2, previous_v2)

    def _process(self, class_index):
        now = self._clock()
        known_name = _IDX_LBL.get(class_index)
        name = known_name if known_name is not None else "NONE"
        prev = self._history[-1]
        self._append_history(class_index)

        idle = class_index == NONE or name == "NONE"
        if name in _HOLDS and (not self._hold_active or class_index == self._hold_label):
            self._hold_active = True
            self._hold_label = class_index
            self._hold_idle_since = None
            out = class_index
        elif self._hold_active:
            if idle:
                if self._hold_idle_since is None:
                    self._hold_idle_since = now
                if (now - self._hold_idle_since) >= self.hold_release_ms:
                    self._hold_active = False
                    self._hold_idle_since = None
                    self._last_fired_at = now
                    out = NONE
                else:
                    out = self._hold_label if self._hold_label is not None else NONE
            else:
                self._hold_idle_since = None
                out = self._hold_label if self._hold_label is not None else NONE
        elif class_index in SWIPE_CODES:
            out = class_index
        elif prev != NONE and class_index != NONE:
            out = NONE
        else:
            out = class_index

        fin = out

        if self.aggregated_doubles and self._pending is not None and (now - self._pending_at) >= WINDOW_MS:
            emitted = _LBL_IDX.get(self._pending)
            fin = emitted if emitted is not None else NONE
            self._pending = None
            self._pending_released = False
            if name in _PINCHES:
                self._pending = name
                self._pending_at = now
        elif self.aggregated_doubles and name in _PINCHES:
            if name == self._pending and self._pending_released:
                self._pending = None
                self._pending_released = False
                doubled = _LBL_IDX.get("DOUBLE_" + name)
                fin = doubled if doubled is not None else NONE
            elif name == self._pending:
                fin = NONE
            else:
                self._pending = name
                self._pending_at = now
                self._pending_released = False
                fin = NONE
        elif self.aggregated_doubles and name == "NONE" and self._pending is not None:
            self._pending_released = True

        if self._last_fired_at is not None and (now - self._last_fired_at) < self.cooldown_ms:
            return NONE
        if (
            fin in SWIPE_CODES
            and self._last_swipe_at is not None
            and (now - self._last_swipe_at) < self.swipe_lockout_ms
        ):
            return NONE
        out_name = _IDX_LBL.get(fin, "NONE")
        if out_name not in _HOLDS and out_name != "NONE":
            self._last_fired_at = now
        if fin in SWIPE_CODES:
            self._last_swipe_at = now
        return fin

    def _append_history(self, class_index):
        self._history.append(class_index)
        if len(self._history) > HISTORY_LEN:
            self._history.pop(0)
