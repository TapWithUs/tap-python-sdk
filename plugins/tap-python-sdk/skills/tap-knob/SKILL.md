---
name: tap-knob
description: Build a virtual knob with a Tap - hold a pinch and twist the wrist to turn a value up or down (volume, brightness, zoom, scroll, color). Use for knob, dial, twist, rotate-to-adjust, slider, volume control, or continuous value control.
---

# Knob (pinch-hold + twist)

Needs the TapXR developer firmware or TapBand: air-gesture holds and IMU roll. TapBand uses the same BLE API and is coming soon. This is the same interaction as the Knob in the TAP_EV sandbox (https://tapwithus.github.io/TAP_EV/).

## How it works

1. The user holds a pinch: `AB_HOLD`..`AE_HOLD` (codes 110-113). That **grabs** a knob. Each pinch is a separate knob, so one hand controls 4 values.
2. While the pinch is held, the wrist **roll** from IMU motion turns the knob. The roll at grab time is the reference; every `step_deg` of roll away from it is one step (+ or -).
3. The user relaxes the hand. After `release_after` consecutive `NONE` (100) packets, the knob is **released**. Waiting for several packets stops one noisy packet from dropping the grab.

Clockwise rotation is a negative change in the roll angle. Counterclockwise rotation is a positive change in the roll angle. This applies to both left and right hands. By default, clockwise increases the value and counterclockwise decreases it, as with volume or brightness. To reverse this, set the knob so that clockwise decreases the value and counterclockwise increases it (`clockwise_increases=False`).

```mermaid
stateDiagram-v2
  idle --> grabbed: pinch hold 110-113
  grabbed --> grabbed: roll delta >= step_deg gives +/- steps
  grabbed --> idle: 4 x NONE (100)
```

## Use the template

Copy [scripts/knob.py](scripts/knob.py). It has:

- `KnobTracker`: pure logic, no Bluetooth. Easy to test and reuse.
  - `on_gesture(code)` returns `"start"`, `"release"`, or `None`.
  - `on_roll(roll)` returns signed int steps (0 when idle). Clockwise increases the value by default.
  - `active` is the knob index 0-3 (AB, AC, AD, AE) or `None`.
- `main()`: connects, checks for `set_feature`, enables the features, and prints 4 values (0-100).

Required device setup (after `await sdk.start()`):

```python
await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)
await sdk.set_feature(DeviceFeatures.IMU_MOTION_DATA, True)
```

Ask the human whether they want gesture filtering enabled. Explain briefly: filtering gives fewer duplicate swipes, steadier holds, and a hold release about 100 ms later. Enable it only if they say yes, with `register_air_gesture_events(cb, filtered=True)`. The template uses the default raw codes.

Wiring:

```python
def on_air_gesture(identifier, data):
    event = knob.on_gesture(int(data[0]))

def on_motion(identifier, motion):
    _, _, _, (roll, _, _) = motion
    steps = knob.on_roll(roll)
    if steps:
        value[knob.active] += steps
```

## Tuning

| Setting | Default | Effect |
|---------|---------|--------|
| `step_deg` | 2.0 | Degrees of roll per step. Larger = slower, more precise. 1-2 for fine values, 5-10 for menu items. |
| `release_after` | 4 | `NONE` packets before release. Raise it if the knob drops while still pinching. |
| `clockwise_increases` | `True` | Clockwise increases the value. Set `False` to reverse. |

- Clamp values (`max(0, min(100, v))`).
- Roll wraps at +/-180; `wrap_degrees` handles crossing it.
- Read the Haptics section in `tap-build-an-app`, and get the human's approval for the haptics plan before wiring it in. Propose one 100 ms vibration on grab. Do not tick on turns or steps.
- Standby: see `tap-standby`. Ignore knob input while the device is in standby.

## Ideas

- System volume: map steps to volume up/down keys (`pynput` `Key.media_volume_up`).
- Four properties of one object: index = size, middle = brightness, ring = opacity, pinky = roundness (what the TAP_EV cube sandbox does).
- Scroll a list: one step = one item, with `step_deg = 8`.

See also `tap-dpad` (pinch-hold that chooses between rotate and drag), `tap-vision-models` (gesture codes and optional filtering), and `tap-standby`.
