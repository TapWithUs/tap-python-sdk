# Events

Callbacks are registered with `TapSDK2` `register_*` methods. They run on the asyncio / Bleak notification path — keep them short or schedule work onto another task.

## Connection

```text
register_connection_events(cb)
cb(serial_number: bytes) -> None
```

Called after framed notifications start, serial is read, and keepalive begins. Decode with `serial_number.decode("utf-8")` when printing.

```text
register_disconnection_events(cb)
cb(client) -> None
```

Passed through to Bleak’s disconnected callback.

## Tap

```text
register_tap_events(cb)
cb(identifier, tapcode) -> None
```

The second argument is a one-element list `[tapcode]` from the framed parser. The bitmask meaning matches `TapSDK`: bit 0 (LSb) is the thumb; bit 4 is the pinky. Example: `[5]` = thumb + middle.

## Air gesture

```text
register_air_gesture_events(cb, raw=False, filtered=False)
cb(identifier, gesture_data) -> None
```

By default `gesture_data` is a one-element list; `gesture_data[0]` matches [`UnifiedAirGestures`](../../reference/enumerations.md#unifiedairgestures). The SDK calls the callback once per packet.

Pass `filtered=True` to receive a string event name: `swipe_left`, `swipe_right`, `swipe_up`, `swipe_down`, `click_index`, `click_middle`, `click_ring`, `click_pinky`, `drag_index`, `drag_middle`, `drag_ring`, `drag_pinky`, `drop`, `fist_begin`, `fist_end`. The callback is then `cb(identifier, event)` where `event` is that string. The SDK may call the callback once per processed event, including zero times for a packet that produces no processed event. The optional filter reduces duplicate swipes, latches a pinch hold until idle has lasted 100 ms, suppresses a second swipe of any direction within 300 ms of the previous swipe, and applies a 200 ms cooldown after a non-hold gesture or a confirmed hold release. A short fist (code 109) produces no processed event. The filter resets on disconnect, when the device enters standby, and when the vision model changes. `raw=True` keeps the original codes. `TapSDK2` has no air-gesture **state** register.

## Raw IMU

```text
register_raw_imu_data_events(cb)   # or register_raw_data_events
cb(identifier, packets: list[dict]) -> None
```

Each dict:

| Key | Type | Description |
|-----|------|-------------|
| `type` | `str` | `"imu"` or `"accl"` |
| `ts` | `int` | Device timestamp (ms) |
| `payload` | `list` | Sample values (scaled or raw LSB) |

Enable with `DeviceFeatures.RAW_IMU_DATA` and optionally `set_imu_sensitivity(..., scaled=True)`.

## IMU motion

```text
register_imu_motion_data_events(cb)
cb(identifier, motion_data) -> None
```

`motion_data` is `(dx, dy, is_mouse, euler_angles)` where `euler_angles` is `[roll, pitch, yaw]` (signed ints). Enable with `DeviceFeatures.IMU_MOTION_DATA`.

## Standby state

```text
register_standby_state_events(cb)
cb(identifier, is_standby: bool) -> None
```

Also resolved by `get_standby_state()`. `DeviceFeatures.STANDBY_GESTURE_DETECTION` is on by default: a double pinch enters or leaves standby, and this callback reports the resulting state. Turn the feature off when only the app should change standby.
