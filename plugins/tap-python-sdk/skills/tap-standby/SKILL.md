---
name: tap-standby
description: Put a TapXR or TapBand in standby and wake it. Use for standby, sleep, wake, double pinch, inactivity timeout, STANDBY_GESTURE_DETECTION, or set_standby_state.
---

# Standby

Standby is `TapSDK2` (TapXR developer firmware and TapBand). Read `tap-getting-started` for the connect order. Read the Haptics section in `tap-build-an-app`, and get the human's approval for the haptics plan before wiring it in. Entering or leaving standby only needs a haptic if the app needs that feedback.

## How standby works

`DeviceFeatures.STANDBY_GESTURE_DETECTION` controls autonomous standby transitions. It is on by default. When it is on, the device detects a double pinch: a double pinch while the device is active puts it into standby, and a double pinch during standby wakes it. The device changes state on its own. There is no separate double-pinch event; the app receives the resulting state change through `register_standby_state_events`.

- In standby, the camera is off and Bluetooth stays connected. Raw IMU data keeps streaming if that feature is enabled.
- Double pinches are ignored while haptics are playing and for 500 ms after any standby transition.
- The app can get or set the standby state at any time.
- On wake, the device restores the IMU settings, the detectors, the feature flags (which are kept during standby), and the camera with the last operating mode and model set by the app. The app does not need to re-apply anything. An operating mode or model set during standby is applied on wake.
- Default settings return only after a reboot or a wake from hibernation.

Python API:

- Enable or disable: `await sdk.set_feature(DeviceFeatures.STANDBY_GESTURE_DETECTION, True or False)`
- Read the feature: `await sdk.get_feature(DeviceFeatures.STANDBY_GESTURE_DETECTION)`
- Change or read standby: `await sdk.set_standby_state(bool)` and `await sdk.get_standby_state()`
- State callback: `sdk.register_standby_state_events(cb)` with `cb(identifier, is_standby)`

Register the callback before `await sdk.start()`. After connect or reconnect, read `await sdk.get_standby_state()` and sync the UI. Stop any inactivity timer on disconnect. Ignore vision events until the device is active.

Serialize calls that enter standby so a timeout and a vision gesture do not send the same transition twice.

## (a) Default: the device handles double pinch

Leave standby gesture detection on, or turn it back on if the app previously disabled it. Listen for the standby-state callback to keep the UI in sync, pause inactivity timing during standby, and ignore vision events until the device is active. Double pinch wakes the device.

Optionally, the app can also send the device to standby after 10–20 seconds of inactivity or when it recognizes a dedicated vision gesture, such as a fist hold. Reset the inactivity timer on meaningful gestures, not on continuous sensor data. The app implements the timer itself.

```python
standby = False

def on_standby(identifier, is_standby):
    global standby
    standby = is_standby
    show_standby(is_standby)
    if is_standby:
        stop_inactivity_timer()
    else:
        restart_inactivity_timer()  # device restored its settings

async def after_start():
    on_standby(identifier, await sdk.get_standby_state())

async def enter_standby():  # optional: timeout or fist hold
    if not standby:
        await sdk.set_standby_state(True)
        on_standby(identifier, await sdk.get_standby_state())

sdk.register_standby_state_events(on_standby)  # before await sdk.start()
```

## (b) Host-only: the app controls every transition

Turn standby gesture detection off. The device no longer enters or leaves standby on a double pinch, and only the app changes the standby state. The user then has no gesture to wake the device, so the app must provide its own wake path, such as a Wake button, before sending the device to standby. Keep using the standby-state callback and read the current state after connecting.

When switching to host-only control, read back the feature and send the device to standby only after confirming that standby gesture detection is off.

```python
async def use_host_only():
    ensure_wake_button()
    await sdk.set_feature(DeviceFeatures.STANDBY_GESTURE_DETECTION, False)
    enabled = await sdk.get_feature(DeviceFeatures.STANDBY_GESTURE_DETECTION)
    if enabled:
        raise RuntimeError("STANDBY_GESTURE_DETECTION is still on")

async def on_wake_button():  # host-only wake path
    await sdk.set_standby_state(False)
    on_standby(identifier, await sdk.get_standby_state())
```

## Docs

- Features: https://tapwithus.github.io/tap-python-sdk/latest/v2/how-to/use-features/
- Events: https://tapwithus.github.io/tap-python-sdk/latest/v2/reference/events/
