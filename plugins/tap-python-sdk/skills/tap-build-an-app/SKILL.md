---
name: tap-build-an-app
description: Build a complete app or interactive experience controlled by a Tap - games, browser pages, presentations, media control, keyboard shortcuts, or creative tools. Use when the user asks to "build", "make", or "create" something with their Tap, especially if they are not a developer.
---

# Build an app with a Tap

The user may not be a developer. Keep the project small, explain how to run it in plain words, and test with the real device.

## Workflow

1. **Ask** (only what is missing): device (Tap Strap / Tap Strap 2 / TapXR; TapBand uses the same API as TapXR and is coming soon), OS, and what the app should do.
2. **Connect first.** Run the `tap-getting-started` quickstart and confirm taps arrive before building anything else.
3. **Pick the input** (load the matching skill):
   - finger taps and combos: `tap-tapping`
   - swipes, pinches, fist: `tap-vision-models`
   - pointer, tilt, rotation: `tap-imu-motion`
   - twist-to-adjust value: `tap-knob` (TapXR developer firmware / TapBand)
   - directions + select + drag/rotate: `tap-dpad` (TapXR developer firmware / TapBand)
   - data recording: `tap-raw-sensors`
   - standby and wake: `tap-standby` (TapXR developer firmware / TapBand)
4. **Pick the output** (pattern below).
5. **Build one interaction, test it with the user, then add the next.**
6. **Give feedback**: follow the **Haptics** section below, and show on-screen state, so the user knows the gesture was seen.
7. **Deliver**: one folder, a `requirements.txt`, and one run command (`python app.py`).

## Core pattern: callbacks to a queue

SDK callbacks run on the Bluetooth path. Do not draw UI or do slow work in them. Put events on an `asyncio.Queue` and handle them in your own loop.

On `TapSDK2`, `register_air_gesture_events` delivers the original `[code]` list by default. Ask the human whether they want gesture filtering enabled. Explain briefly: filtering gives fewer duplicate swipes, steadier holds, and a hold release about 100 ms later. Enable it only if they say yes, with `register_air_gesture_events(cb, filtered=True)`. See `tap-vision-models` and [`examples/gesture_postprocessing.py`](https://github.com/TapWithUs/tap-python-sdk/blob/master/examples/gesture_postprocessing.py).

```python
import asyncio
from tapsdk import (
    DeviceFeatures,
    InputModeController,
    ModelTypes,
    VisionSensorOpModes,
    connect,
)

def first(v):
    return v[0] if isinstance(v, (list, tuple)) else v

async def main():
    events = asyncio.Queue()
    sdk = await connect()
    sdk.register_tap_events(lambda i, t: events.put_nowait(("tap", first(t))))
    sdk.register_air_gesture_events(lambda i, g: events.put_nowait(("air", first(g))))
    await sdk.start()
    if hasattr(sdk, "set_input_mode"):
        await sdk.set_input_mode(InputModeController())
    else:
        await sdk.set_feature(DeviceFeatures.MODEL_DETECTION, True)
        await sdk.set_vision_sensor_model(ModelTypes.TAPPING)
        await sdk.set_vision_sensor_op_mode(VisionSensorOpModes.TRIGGER)

    while True:
        kind, code = await events.get()
        handle(kind, code)

asyncio.run(main())
```

## Haptics

Use haptics to tell the user that a gesture has been registered, without overwhelming them.

- **Agree on a plan first.** Before wiring in any haptic, follow the verification instruction in this section: propose which events buzz, with which pattern and duration, and wait for the human's approval.
- **One haptic per registered gesture.** Vibrate once when an actionable gesture is detected. Do not vibrate on repeated packets, every knob step, continuous dragging or cursor movement. If one gesture produces several events, choose one of them.
- **Send the vibration** with `await sdk.send_vibration_sequence(...)`. Pass alternating on and off durations in milliseconds, starting with on, in 10 ms steps. A sequence can contain up to 18 values. The minimums in this guidance are stricter than the values the SDK technically accepts.

| Device | Motors | Single haptic | Bursts |
|--------|--------|---------------|--------|
| TapXR, Tap Strap, Tap Strap 2 | TapXR: ERM, more prominent vibration | At least 100 ms | At least 50 ms per pulse |
| TapBand | LRA, subtler vibration | 100 ms | 40 ms per pulse |
| TapWB, TapClip | LRA, subtler vibration | 100 ms | 40 ms per pulse |

- **Never go below these minimums.** On TapXR, Tap Strap and Tap Strap 2, a single haptic is at least 100 ms; 50 ms pulses are only for bursts, for example 50 ms on, 100 ms off, 50 ms on. On TapBand, TapWB, and TapClip, use 100 ms for a single haptic and 40 ms per pulse in bursts. Limit bursts to 3 pulses, with at least a 100 ms pause between pulses.
- **Several or unknown devices.** If the app supports several device models, use the longest values: those for TapXR, Tap Strap and Tap Strap 2. If the device is unknown, ask the developer which device the app targets, and use the same longer values until then.
- **Reserve bursts** for less frequent events, such as an error or the end of a mode, so they remain distinct from ordinary confirmations.
- **Follow the approved plan.** Wire in exactly the haptics the human approved. Do not add separate settings to turn individual haptics on or off.

**Verify the haptics plan with the human.** Before adding or changing any vibration code, show the human a haptics plan. For each device the app supports, list every event that will vibrate, why it needs feedback, and the pattern: each vibration and pause in milliseconds, plus the total duration. Also list the main events that will stay silent. Check that every vibration meets the minimum for that device and that a single gesture does not trigger several vibrations. Combine the recommendations from all skills used in the app into one plan. Do not wire in haptics until the human explicitly approves the plan, even when copying a template that already contains vibrations. If the human requests changes, show the revised plan and wait again. Ask again if a later change adds a haptic event or changes a pattern. Wire in only the approved plan, without adding settings to enable or disable individual haptics.

## Output patterns

| Output | How | Extra install |
|--------|-----|---------------|
| Terminal | `print`, or `rich` for a live view | none / `rich` |
| Browser page (best for visual apps) | Python sends events over a WebSocket; an HTML page reacts | `websockets` |
| Keyboard / media keys (control other apps) | `pynput` key presses | `pynput` |
| Game window | `pygame` loop reads a thread-safe `queue.Queue` | `pygame` |
| Sound / music | `simpleaudio`, or a browser page with Web Audio | varies |

### Browser bridge (WebSocket)

```python
# pip install websockets
import json, websockets

clients = set()

async def ws_handler(ws):
    clients.add(ws)
    try:
        await ws.wait_closed()
    finally:
        clients.discard(ws)

async def broadcast(event):
    msg = json.dumps(event)
    for ws in list(clients):
        await ws.send(msg)

# in main(): await websockets.serve(ws_handler, "localhost", 8765)
# in the loop: await broadcast({"kind": kind, "code": code})
```

```html
<script>
  const ws = new WebSocket("ws://localhost:8765");
  ws.onmessage = (e) => { const ev = JSON.parse(e.data); /* update the page */ };
</script>
```

Serve the HTML with `python -m http.server` or open the file directly.

### pygame (blocking loop)

pygame needs the main thread. Run the Tap SDK in a background thread with its own event loop and pass events through `queue.Queue`:

```python
import queue, threading
q = queue.Queue()
threading.Thread(target=lambda: asyncio.run(tap_main(q)), daemon=True).start()
# in the pygame loop: while not q.empty(): handle(*q.get_nowait())
```

## Rules

- Do not add dependencies to the SDK. Add them to the app's `requirements.txt`.
- Use a virtual environment (`python3 -m venv .venv`). Requires Python 3.10 or newer.
- Add a keyboard fallback (arrow keys, space) so the user can test the app without the Tap.
- Show connection status on screen ("Connecting...", "Connected", "Disconnected").
- macOS: Bluetooth permission for the terminal; Accessibility permission when sending keys.
- If the device does not connect, use the troubleshooting table in `tap-getting-started`.
- For standby and wake, use `tap-standby`.
