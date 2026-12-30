"""Knob: hold a pinch and twist the hand to turn a value up or down.

Needs the TapXR developer firmware or TapBand (air-gesture holds + IMU roll).

Run:  python knob.py
Hold thumb+index (AB) and roll the wrist: the value changes. Relax the hand to release.
Each pinch (AB, AC, AD, AE) is a separate knob, so one hand controls four values.

Clockwise rotation is a negative change in roll. By default clockwise increases
the value (clockwise_increases=True).
"""
import asyncio

DRAG_EVENTS = {
    "drag_index": 0,
    "drag_middle": 1,
    "drag_ring": 2,
    "drag_pinky": 3,
}


def wrap_degrees(delta):
    """Shortest signed angle, so crossing +/-180 does not jump."""
    return (delta + 180) % 360 - 180


class KnobTracker:
    """Turns processed air-gesture events plus IMU roll into knob steps.

    on_gesture(event) -> "start" | "release" | None
    on_roll(roll)     -> signed int steps (0 when idle)
    active            -> knob index 0-3 while a pinch is held, else None

    Clockwise rotation is a negative roll delta. With clockwise_increases=True
    (default), clockwise increases the value.
    """

    def __init__(self, step_deg=2.0, clockwise_increases=True):
        self.step_deg = step_deg
        self.clockwise_increases = clockwise_increases
        self.active = None
        self._anchor = None

    def on_gesture(self, event):
        if event == "drop":
            if self.active is None:
                return None
            self.active = None
            self._anchor = None
            return "release"
        knob = DRAG_EVENTS.get(event)
        if knob is None or knob == self.active:
            return None
        self.active = knob
        self._anchor = None
        return "start"

    def on_roll(self, roll):
        if self.active is None:
            return 0
        if self._anchor is None:
            self._anchor = roll
            return 0
        steps = int(wrap_degrees(roll - self._anchor) / self.step_deg)
        if steps:
            self._anchor = wrap_degrees(self._anchor + steps * self.step_deg)
            if self.clockwise_increases:
                steps = -steps
        return steps


async def main():
    from tapsdk import DeviceFeatures, ModelTypes, VisionSensorOpModes, connect

    sdk = await connect()
    if not hasattr(sdk, "set_feature"):
        raise SystemExit(
            "The knob needs the TapXR developer firmware or TapBand: "
            "air-gesture holds and IMU roll."
        )

    knob = KnobTracker()
    values = [50, 50, 50, 50]
    loop = asyncio.get_running_loop()

    def on_air_gesture(identifier, event):
        result = knob.on_gesture(event)
        if result == "start":
            print(f"knob {knob.active} grabbed")
            loop.create_task(sdk.send_vibration_sequence([100]))
        elif result == "release":
            print("released")

    def on_motion(identifier, motion):
        _, _, _, (roll, _, _) = motion
        steps = knob.on_roll(roll)
        if steps:
            i = knob.active
            values[i] = max(0, min(100, values[i] + steps))
            print(f"knob {i}: {values[i]:3d} {'#' * (values[i] // 5)}")

    sdk.register_air_gesture_events(on_air_gesture)
    sdk.register_imu_motion_data_events(on_motion)
    await sdk.start()
    await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
    await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
    await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)
    await sdk.set_feature(DeviceFeatures.IMU_MOTION_DATA, True)
    print("ready - hold a pinch and twist (Ctrl+C to quit)")
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
