---
name: tap-dpad
description: Build a D-Pad style controller with a Tap - swipes for directions, short pinches to select, pinch-hold that locks into rotate (twist) or drag (move) mode, fist-hold to hide. Use for D-Pad, menu navigation, select and move, drag and drop, rotate objects, or game controls with gestures.
---

# D-Pad (swipe, pinch, hold to rotate or drag)

Needs the TapXR developer firmware or TapBand: air gestures and IMU motion. TapBand uses the same BLE API and is coming soon. This is the same interaction as the D-Pad page in the TAP_EV sandbox (https://tapwithus.github.io/TAP_EV/).

## Interaction

| User does | Processed event | D-Pad event |
|-----------|-----------------|-------------|
| Swipe left / right / up / down | `swipe_left` ... | `("direction", "left")` ... |
| Short pinch thumb + index / middle / ring / pinky | `click_index` ... | `("pinch", 0..3)` (only when nothing is held) |
| Hold a pinch | `drag_index` ... | `("hold", i)`, mode `pending` |
| ...and twist 25° or more within 1 s | IMU roll | `("mode", "rotate")`, then `("rotate", degrees)` |
| ...and do not twist | - | after 1 s `("mode", "drag")`, then `("drag", dx, dy)` |
| Relax the hand | `drop` | `("release", i)`: snap back or drop the item |
| Hold a fist | `fist_begin` | `("hide",)`; then `fist_end` gives `("show",)` |

The SDK already filters repeated gesture packets. Feed the processed events from `register_air_gesture_events` into the template. Pass `raw=True` only if the app needs the original codes.

```mermaid
stateDiagram-v2
  idle --> pending: pinch hold
  pending --> rotate: roll travel >= 25 deg
  pending --> drag: 1 s without enough roll
  rotate --> idle: drop
  drag --> idle: drop
  idle --> hidden: fist hold
  hidden --> idle: fist end
```

## Use the template

Copy [scripts/dpad.py](scripts/dpad.py). It has:

- `DpadStateMachine`: pure logic, no Bluetooth. All methods take `now` in seconds (`time.monotonic()`) and return a list of event tuples.
  - `on_gesture(event, now)`: feed processed air-gesture events.
  - `on_motion(dx, dy, roll, now)`: feed IMU motion.
  - `tick(now)`: optional; locks drag mode on time if motion packets stop.
  - `held`, `mode`, `hidden`: current state for drawing the UI.
- `main()`: connects, checks for `set_feature`, enables features, and prints events.

Required device setup (after `await sdk.start()`):

```python
await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
await sdk.set_vision_sensor_model(ModelTypes.AIR_GESTURE)
await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.STREAM)
await sdk.set_feature(DeviceFeatures.IMU_MOTION_DATA, True)
```

## Tuning

| Argument | Default | Effect |
|----------|---------|--------|
| `rotate_lock_deg` | 25 | Roll travel needed to choose rotate. Raise it if drag is chosen too rarely. |
| `lock_window_s` | 1.0 | Time to decide between rotate and drag. |

- `drag` deltas are raw device units. Multiply by a gain (TAP_EV uses about 0.45 px per unit) and clamp to the screen.
- `rotate` gives degrees relative to the start of the hold. TAP_EV multiplies by 1.8 for a stronger visual turn.
- If a drag should not stay after release, snap the item back on `("release", i)` (TAP_EV does this).
- Read the Haptics section in `tap-build-an-app`, and get the human's approval for the haptics plan before wiring it in. Propose one 100 ms vibration when a pinch or hold is registered. Do not vibrate again on mode lock, and do not vibrate during dragging or rotating. Also propose swipes if the user needs feedback for navigation.
- Standby: see `tap-standby`. Ignore D-Pad input while the device is in standby.

## Ideas

- Browser game: 4 shapes, each selected by its pinch; hold to rotate or move it. Use the WebSocket bridge from `tap-build-an-app`.
- Menu: swipes move focus in a grid, pinch index = OK, pinch middle = back, fist = close.
- Photo viewer: swipes = next / previous, hold + twist = rotate, hold + drag = pan.

See also `tap-knob` (hold + twist for values), `tap-vision-models` (processed gesture events), and `tap-standby`.
