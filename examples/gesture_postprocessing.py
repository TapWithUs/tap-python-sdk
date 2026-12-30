"""Print processed air-gesture events from TapSDK2.

Pass filtered=True to register_air_gesture_events. The filter reduces
duplicate swipes, holds a pinch through short dropouts, and releases a hold
about 100 ms after idle starts.

Without filtered=True, the callback receives the original [code] list.

Run:  python examples/gesture_postprocessing.py
"""
import asyncio

from tapsdk import DeviceFeatures, ModelTypes, VisionSensorOpModes, connect


def on_air_gesture(identifier, event):
    print("gesture", event)


async def main():
    sdk = await connect()
    if not hasattr(sdk, "set_feature"):
        raise SystemExit(
            "Processed air gestures need the TapXR developer firmware or TapBand."
        )

    sdk.register_air_gesture_events(on_air_gesture, filtered=True)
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
