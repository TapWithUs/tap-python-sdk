# Features model

On `TapSDK2`, the device does not use Text / Controller / Raw mode writes. Streams and behaviors are toggled with [`DeviceFeatures`](../../reference/enumerations.md#devicefeatures) over framed GATT writes.

## Why features instead of modes

`TapSDK` input modes are a single personality for the whole device (who receives HID vs app events). Developer firmware exposes independent streams: model detection (taps / air gestures), IMU motion, raw IMU, standby, and vision sensor settings. Your app enables only what it needs. The TapXR developer firmware has the full gesture set; TapBand uses the same BLE API.

`register_air_gesture_events` delivers the original air-gesture codes by default. Pass `filtered=True` for optional host-side processing that turns those codes into event names such as `swipe_left`. `DeviceFeatures.STANDBY_GESTURE_DETECTION` is on by default: a double pinch puts the device in standby, and a double pinch wakes it.

## Typical flow

1. `await connect()` → `TapSDK2`
2. Register callbacks
3. `await sdk.start()` (notifications + keepalive)
4. `set_feature(...)` / vision / IMU helpers as needed

## Related

- Recipes: [Use features](../how-to/use-features.md)
- API: [TapSDK2](../reference/tapsdk2.md)
- Wire path: [Connection model](connection-model.md)
