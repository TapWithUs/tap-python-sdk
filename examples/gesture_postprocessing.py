"""Print processed air-gesture events from TapSDK2.

The SDK filters repeats, holds, and swipes. A hold releases after 150 ms of
idle. A second swipe of any direction is suppressed for 300 ms. Each
registered gesture arrives once: swipe_*, click_*, drag_*, drop, fist_begin,
fist_end.

Pass raw=True to register_air_gesture_events to print the original codes.

Run:  python examples/gesture_postprocessing.py
"""
import asyncio

from tapsdk import DeviceFeatures, ModelTypes, VisionSensorOpModes, connect


def on_air_gesture(identifier, event):
    print("gesture", event)


# def on_raw_gesture(identifier, data):
#     print("raw", data)
# sdk.register_air_gesture_events(on_raw_gesture, raw=True)


async def main():
    sdk = await connect()
    if not hasattr(sdk, "set_feature"):
        raise SystemExit(
            "Processed air gestures need the TapXR developer firmware or TapBand."
        )

    sdk.register_air_gesture_events(on_air_gesture)
    await sdk.start()
    await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
    await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
    await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)
    print("Swipe, pinch, hold, or make a fist. Ctrl+C to quit.")
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
