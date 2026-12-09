# Swing Replay

Instant slow-motion swing replay for a home golf simulator, on Windows.

Swing Replay listens for the sound of the club hitting the ball, keeps the last few seconds from one or two high-speed USB cameras, and plays the swing back in slow motion right after the shot. It runs beside your simulator software and doesn't connect to it, so it works the same with GSPro, Awesome Golf or anything else.

It was built for a setup with a Garmin Approach R50 launch monitor, where the launch monitor talks straight to the simulator and there's no shot signal to hook into. A microphone is the trigger instead.

> **Early version.** This repository currently holds the camera diagnostic tools and the tests. The main app (`SwingReplay.py`), its installer and its settings file will be added soon.

## What's here

| Path | What it does |
| --- | --- |
| `tools/CAMERA-CHECK.bat` + `camera_check.py` | Finds every camera Windows will give the app, under both video backends, and saves a snapshot from each so you can tell which is which. |
| `tools/BOTH-CAMERAS.bat` + `both_cameras.py` | Runs both cameras at the same time at a ladder of modes and reports the fastest mode both can hold. |
| `tools/SLOW-CAMERA.bat` + `slow_camera.py` | Explains a slow or black camera: real frame rate, brightness, auto exposure, and whether a smaller MJPG mode helps. |
| `tools/LIST-DEVICES.bat` | Asks Windows directly which imaging devices it sees, with no Python needed. |
| `tests/` | Tests for camera discovery and the Setup screen. They need `SwingReplay.py`, so they won't run until the app is added. |

Each tool writes its report to a `*_log.txt` file next to it, so the result survives the window closing.

## Hardware

- A Windows PC
- One or two USB (UVC) cameras. Global shutter and 120 fps at 720p is a good target.
- A USB microphone near the mat
- Plenty of flicker-free light. High frame rates need short exposures.
- Each camera on its own USB controller. Two high-speed cameras on one controller usually starve each other.

## Setup

1. Install Python 3.10 or newer from python.org and tick "Add Python to PATH".
2. Install the libraries:
   ```
   pip install -r requirements.txt
   ```
3. Close Swing Replay if it's open, then double-click any `.bat` file in `tools/`.

## License

MIT. See [LICENSE](LICENSE).
