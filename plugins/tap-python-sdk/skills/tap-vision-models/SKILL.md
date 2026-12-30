---
name: tap-vision-models
description: Switch the TapXR / TapBand vision model between TAPPING and AIR_GESTURE, set the op mode, and decode UnifiedAirGestures (swipes, pinches, holds, fist). Use for air gestures, pinch, swipe, fist, model switching, or AirGestures on Tap Strap.
---

# Vision models and air gestures

Model switching is `TapSDK2` (`set_feature` / vision helpers). That is the TapXR developer firmware and TapBand (same BLE API; TapBand is coming soon). `register_air_gesture_events` delivers the original `UnifiedAirGestures` codes by default.

Ask the human whether they want gesture filtering enabled. Explain briefly: filtering gives fewer duplicate swipes, steadier holds, and a hold release about 100 ms later. Enable it only if they say yes, with `register_air_gesture_events(cb, filtered=True)`.

The device runs one vision model at a time:

| `ModelTypes` | Output | Callback |
|--------------|--------|----------|
| `TAPPING` | finger taps | `register_tap_events`: `cb(id, [tapcode])` |
| `AIR_GESTURE` | swipes, pinches, holds, fist | `register_air_gesture_events`: `cb(id, [code])`; `filtered=True` gives `cb(id, event: str)` |

| `VisionSensorOpModes` | Meaning | Use with |
|-----------------------|---------|----------|
| `TRIGGER` | Run the model when a tap-like trigger occurs | `TAPPING` |
| `STREAM` | Run the model all the time | `AIR_GESTURE` |
| `STREAM_ON_TRIGGER` | Start streaming after a trigger | experiments |

## Enable and switch

```python
from tapsdk import DeviceFeatures, ModelTypes, UnifiedAirGestures, VisionSensorOpModes, connect

async def use_air_gestures(sdk):
    await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
    await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
    await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)

async def use_tapping(sdk):
    await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
    await sdk.set_vision_sensor_model(ModelTypes.TAPPING)
    await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.TRIGGER)
```

Call these after `await sdk.start()`. You can switch at runtime, as often as needed. Read the current state with `await sdk.get_vision_sensor_model()` and `await sdk.get_vision_sensor_op_mode()` (each returns the enum; they time out after 2 s if the device does not answer).

To start from a clean state, turn all features off first:

```python
for feature in DeviceFeatures:
    await sdk.set_feature(feature, False)
```

## UnifiedAirGestures codes

The TapXR developer firmware supports the full set: taps, thumb swipes up/down/left/right, thumb-to-finger pinches with hold, fist with hold. TapBand uses the same codes.

Letters: A = thumb, B = index, C = middle, D = ring, E = pinky. "AB" = thumb touches index (pinch).

| Code | Name | Meaning |
|------|------|---------|
| 100 | `COMBINED_GESTURE_NONE` | No gesture / hand relaxed. Use it as "release" after a hold. |
| 101 | `COMBINED_GESTURE_LEFT` | Swipe left |
| 102 | `COMBINED_GESTURE_RIGHT` | Swipe right |
| 103 | `COMBINED_GESTURE_UP` | Swipe up |
| 104 | `COMBINED_GESTURE_DOWN` | Swipe down |
| 105-108 | `COMBINED_GESTURE_AB` / `AC` / `AD` / `AE` | Short pinch: thumb + index / middle / ring / pinky |
| 109 | `COMBINED_GESTURE_FIST` | Fist |
| 110-113 | `COMBINED_GESTURE_AB_HOLD` ... `AE_HOLD` | Pinch held |
| 114 | `COMBINED_GESTURE_FIST_HOLD` | Fist held |

```python
def on_air_gesture(identifier, data):
    gesture = UnifiedAirGestures(int(data[0]))
    if gesture is UnifiedAirGestures.COMBINED_GESTURE_LEFT:
        go_back()
```

The device sends gesture packets continuously in `STREAM` mode, so the same code repeats. To act once per gesture, act when the code **changes**, or ignore repeats within about 40 ms. Holds repeat until the hand relaxes and `NONE` (100) arrives. Wait for a few `NONE` packets in a row before you treat a hold as released (see `tap-dpad`).

## Optional gesture filtering

Ask the human first. If they say yes, pass `filtered=True`. The callback then receives one event per registered gesture:

- Fewer duplicate swipes. No two swipes, of any direction, are emitted within 300 ms of the previous swipe.
- Steadier holds. A hold stays latched until idle has lasted at least 100 ms. A shorter dropout keeps the hold.
- Hold release is about 100 ms later than the first idle packet.
- A 200 ms cooldown follows each non-hold gesture or confirmed hold release.

| Processed event | Meaning |
|-----------------|---------|
| `swipe_left` / `swipe_right` / `swipe_up` / `swipe_down` | Swipe |
| `click_index` / `click_middle` / `click_ring` / `click_pinky` | Short pinch |
| `drag_index` / `drag_middle` / `drag_ring` / `drag_pinky` | Pinch hold started |
| `drop` | Pinch hold ended |
| `fist_begin` / `fist_end` | Fist hold started / ended |

A short fist (code 109) produces no processed event.

```python
def on_air_gesture(identifier, event):
    if event == "swipe_left":
        go_back()
    elif event == "click_index":
        select_item()
    elif event == "drag_index":
        begin_grab()
    elif event == "drop":
        end_grab()

sdk.register_air_gesture_events(on_air_gesture, filtered=True)
```

Runnable sample: [`examples/gesture_postprocessing.py`](https://github.com/TapWithUs/tap-python-sdk/blob/master/examples/gesture_postprocessing.py).

The SDK resets the filter on disconnect, when the device enters standby, and when the vision model changes. Do not filter processed events a second time. `raw=True` is harmless and keeps the original codes.

Read the Haptics section in `tap-build-an-app`, and get the human's approval for the haptics plan before wiring it in. Propose one 100 ms vibration when a swipe, fist, or mode switch is registered, unless another skill already gives that event a haptic. Propose a standby haptic only if the app needs it.

## Example: switch models with a gesture

Fist-hold switches to tapping; all-five-finger tap (31) switches back:

```python
loop = asyncio.get_running_loop()

def on_air_gesture(identifier, data):
    if data[0] == UnifiedAirGestures.COMBINED_GESTURE_FIST_HOLD.value:
        loop.create_task(use_tapping(sdk))

def on_tap(identifier, data):
    if data[0] == 31:
        loop.create_task(use_air_gestures(sdk))
```

## Standby

See `tap-standby`. By default `STANDBY_GESTURE_DETECTION` is on: a double pinch puts the device in standby, and a double pinch wakes it. The app listens with `register_standby_state_events`. On wake the device restores its settings.

## Tap Strap / Tap Strap 2 air gestures

`TapSDK` has no model switching. In `InputModeController()`, `register_air_gesture_events` gives `cb(id, gesture: int)` that matches `AirGestures` (for example `UP_ONE_FINGER`, `LEFT_TWO_FINGERS`, `PINCH`, `THUMB_FINGER`, `STATE_FIST`). `register_air_gesture_state_events` gives `cb(id, MouseModes)` when the air-mouse state changes. Normalize with `first()` if you share a callback with `TapSDK2`.

## Docs

- Features model: https://tapwithus.github.io/tap-python-sdk/latest/v2/explanation/features/
- Use features: https://tapwithus.github.io/tap-python-sdk/latest/v2/how-to/use-features/
- Enumerations: https://tapwithus.github.io/tap-python-sdk/latest/reference/enumerations/
