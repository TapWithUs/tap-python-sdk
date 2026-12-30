# Use features

Recipes for `TapSDK2` (TapXR developer firmware and TapBand). Prefer `await connect()` so firmware detection picks `TapSDK2` automatically; or construct `TapSDK2()` when you know the firmware.

There is no `set_input_mode`. Enable streams with [`DeviceFeatures`](../../reference/enumerations.md#devicefeatures).

## Connect and enable features

```python
import asyncio
from tapsdk import DeviceFeatures, TapSDK2, connect
from tapsdk.enumerations import (
    ImuAcclSensitivity,
    ImuGyroSensitivity,
    ModelTypes,
    VisionSensorOpModes,
)

async def main():
    sdk = await connect()
    assert isinstance(sdk, TapSDK2)

    sdk.register_tap_events(lambda id, code: print("tap", code))
    sdk.register_air_gesture_events(lambda id, data: print("air", data))
    sdk.register_imu_motion_data_events(lambda id, motion: print("motion", motion))
    sdk.register_raw_imu_data_events(lambda id, packets: print("raw", len(packets)))
    sdk.register_standby_state_events(lambda id, s: print("standby", s))

    await sdk.start()

    # Turn unrelated streams off first (example pattern)
    for feature in DeviceFeatures:
        await sdk.set_feature(feature, False)

    await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
    await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
    await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)

    await asyncio.Event().wait()

asyncio.run(main())
```

## Receive air gestures

The TapXR developer firmware supports the full set: thumb swipes, pinches with hold, fist with hold. TapBand uses the same BLE API. `register_air_gesture_events` delivers the original codes by default. Pass `filtered=True` to receive processed events.

```python
from tapsdk import UnifiedAirGestures

def on_air_gesture(identifier, data):
    gesture = UnifiedAirGestures(int(data[0]))
    print(gesture.name)

sdk.register_air_gesture_events(on_air_gesture)
await sdk.start()
await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)
```

Codes: `COMBINED_GESTURE_LEFT` / `RIGHT` / `UP` / `DOWN` (swipes), `AB`–`AE` (pinches), `AB_HOLD`–`AE_HOLD`, `FIST` / `FIST_HOLD`, `NONE` (release). Optional filtering gives fewer duplicate swipes, steadier holds, and a hold release about 100 ms later. With `filtered=True`, the callback receives a string event name:

```python
def on_filtered(identifier, event):
    print(event)  # str, for example "swipe_left"

sdk.register_air_gesture_events(on_filtered, filtered=True)
```

See [Enumerations](../../reference/enumerations.md#unifiedairgestures) and [`examples/gesture_postprocessing.py`](https://github.com/TapWithUs/tap-python-sdk/blob/master/examples/gesture_postprocessing.py).

## Stream IMU motion

```python
await sdk.set_feature(DeviceFeatures.IMU_MOTION_DATA, True)
# callback: (identifier, (dx, dy, is_mouse, [roll, pitch, yaw]))
```

## Stream raw IMU

```python
await sdk.set_feature(DeviceFeatures.RAW_IMU_DATA, True)
await sdk.set_imu_sensitivity(
    xl_sensitivity=ImuAcclSensitivity.G2,
    gyro_sensitivity=ImuGyroSensitivity.DPS125,
    scaled=True,
)
```

Packet dicts use `type` / `ts` / `payload`. See [Events](../reference/events.md#raw-imu).

## Standby

`STANDBY_GESTURE_DETECTION` is on by default. A double pinch puts the device in standby, and a double pinch wakes it. The device changes state on its own. Listen with `register_standby_state_events`. On wake, the device restores IMU settings, detectors, feature flags, and the camera with the last operating mode and model. The app does not need to re-apply anything.

To let only the app control standby, turn the feature off, confirm with `get_feature`, and provide a wake path such as a button before sending the device to standby.

```python
sdk.register_standby_state_events(lambda id, standby: print("standby", standby))
await sdk.start()
print("standby", await sdk.get_standby_state())

await sdk.set_feature(DeviceFeatures.STANDBY_GESTURE_DETECTION, True)
await sdk.set_standby_state(False)
is_standby = await sdk.get_standby_state()
```

## Haptics

```python
await sdk.send_vibration_sequence([500, 200, 500])
# same as await sdk.set_haptic_pattern([...])
```

Full demo that cycles features: [`examples/features.py`](https://github.com/TapWithUs/tap-python-sdk/blob/master/examples/features.py). API surface: [TapSDK2 reference](../reference/tapsdk2.md).
