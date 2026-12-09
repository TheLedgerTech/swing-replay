"""
both_cameras.py - can your two cameras actually run AT THE SAME TIME?

camera_check.py opens cameras one at a time. That proves Windows can see
them, which is not the same question. The app opens both at once, at high
frame rate, in MJPG - and two cameras sharing one USB controller routinely
fail exactly there: each is fine alone, and together the second one starves.

This opens both together, at a ladder of modes from the most demanding
down, and measures the frame rate each one actually sustains. The answer
tells you what to put in swingreplay_config.json, or whether the two
cameras need to be on different USB controllers.

EASIEST WAY TO RUN IT
    Double-click BOTH-CAMERAS.bat

Close SwingReplay first - it holds the cameras itself.
"""

import json
import os
import sys
import threading
import time
import traceback
from datetime import datetime

os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_VIDEOIO_DEBUG", "0")

MEASURE = 4.0        # seconds of streaming per mode
WARMUP = 12          # frames discarded while a mode settles
SETTLE = 0.6         # between modes, so devices release properly
LOGFILE = "both_cameras_log.txt"
CONFIG = "swingreplay_config.json"

# Most demanding first. The first mode both cameras sustain is the answer.
MODES = [
    (1280, 720, 120),
    (1280, 720, 60),
    (1280, 720, 30),
    (800, 600, 60),
    (640, 480, 120),
    (640, 480, 60),
    (640, 480, 30),
]

HERE = os.path.dirname(os.path.abspath(__file__))
try:
    os.chdir(HERE)
except OSError:
    pass

_log = None


def say(line=""):
    print(line, flush=True)
    if _log is not None:
        _log.write(line + "\n")
        _log.flush()


def hold(message="Press Enter to close this window."):
    print()
    try:
        input(message)
    except (EOFError, KeyboardInterrupt):
        pass


def find_indices(cv2, limit=10):
    """Which camera slots actually hand over a picture."""
    found = []
    for i in range(limit):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW if sys.platform.startswith("win")
                               else cv2.CAP_ANY)
        try:
            if cap.isOpened():
                for _ in range(6):
                    ok, frame = cap.read()
                    if ok and frame is not None:
                        found.append(i)
                        break
                    time.sleep(0.1)
        finally:
            cap.release()
        if found and found[-1] == i:
            time.sleep(0.3)
    return found


class Streamer(threading.Thread):
    """One camera, opened and measured exactly the way the app does it."""

    def __init__(self, cv2, index, width, height, fps):
        super().__init__(daemon=True)
        self.cv2, self.index = cv2, index
        self.want = (width, height, fps)
        self.opened = False
        self.actual = None         # what the driver negotiated
        self.frames = 0
        self.measured = 0.0
        self.error = None
        self.ready = threading.Event()
        self.go = threading.Event()
        self.stop_now = threading.Event()

    def run(self):
        cv2 = self.cv2
        width, height, fps = self.want
        cap = None
        try:
            backend = (cv2.CAP_DSHOW if sys.platform.startswith("win")
                       else cv2.CAP_ANY)
            cap = cv2.VideoCapture(self.index, backend)
            if not cap.isOpened():
                self.error = "would not open"
                return
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            cap.set(cv2.CAP_PROP_FPS, fps)

            for _ in range(WARMUP):          # let the new mode settle
                cap.read()
            ok, frame = cap.read()
            if not ok or frame is None:
                self.error = "opened but sent no picture in this mode"
                return
            got_h, got_w = frame.shape[:2]
            self.actual = (got_w, got_h)
            self.opened = True
        except Exception as exc:
            self.error = str(exc)[:60]
            return
        finally:
            self.ready.set()

        try:
            self.go.wait(timeout=10)         # both cameras start together
            start = time.perf_counter()
            while not self.stop_now.is_set():
                ok, frame = cap.read()
                if ok and frame is not None:
                    self.frames += 1
                if time.perf_counter() - start > MEASURE + 1.0:
                    break
            self.measured = time.perf_counter() - start
        except Exception as exc:
            self.error = str(exc)[:60]
        finally:
            if cap is not None:
                cap.release()

    @property
    def rate(self):
        return self.frames / self.measured if self.measured > 0 else 0.0


def try_mode(cv2, indices, width, height, fps):
    """Run every camera at once in this mode and measure each."""
    streamers = [Streamer(cv2, i, width, height, fps) for i in indices]
    for s in streamers:
        s.start()
    for s in streamers:
        s.ready.wait(timeout=20)

    if all(s.opened for s in streamers):
        for s in streamers:
            s.go.set()
        time.sleep(MEASURE)
    for s in streamers:
        s.stop_now.set()
        s.go.set()                            # release anyone still waiting
    for s in streamers:
        s.join(timeout=12)
    return streamers


def run(cv2):
    say("=" * 68)
    say("  Both cameras at once")
    say(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}   "
        f"python {sys.version.split()[0]}")
    say("=" * 68)
    say()
    say("  Close SwingReplay first - it holds the cameras itself.")
    say()
    say("  Looking for cameras...")
    indices = find_indices(cv2)
    if len(indices) < 2:
        say()
        say(f"  Found {len(indices)} camera(s): {indices or 'none'}")
        say("  This test needs two. Run CAMERA-CHECK.bat to see why the")
        say("  other one isn't there.")
        return
    say(f"  Found cameras at index {', '.join(str(i) for i in indices)}")

    wanted = None
    if os.path.exists(CONFIG):
        try:
            with open(CONFIG, encoding="utf-8") as fh:
                cfg = json.load(fh)
            wanted = (cfg.get("width"), cfg.get("height"), cfg.get("fps"))
            say(f"  Your app is set to {wanted[0]}x{wanted[1]} @ {wanted[2]}fps")
        except Exception:
            pass
    say()
    say(f"  Testing each mode for {MEASURE:.0f}s with both running together.")
    say("  This takes a minute or so.")
    say()
    say(f"  {'mode':>18}   {'camera ' + str(indices[0]):>14}   "
        f"{'camera ' + str(indices[1]):>14}")
    say("  " + "-" * 50)

    best = None
    results = []
    for width, height, fps in MODES:
        streamers = try_mode(cv2, indices, width, height, fps)
        label = f"{width}x{height} @ {fps}"
        cells = []
        for s in streamers:
            if s.error:
                cells.append(f"{s.error[:14]:>14}")
            else:
                shown = f"{s.rate:.0f}fps"
                if s.actual and s.actual != (width, height):
                    shown += "*"          # driver gave a different size
                cells.append(f"{shown:>14}")
        say(f"  {label:>18}   " + "   ".join(cells))

        ok = all(not s.error for s in streamers)
        # Count it as sustained only if BOTH hold most of the asked-for rate.
        sustained = ok and all(s.rate >= fps * 0.75 for s in streamers)
        results.append((label, width, height, fps, ok, sustained,
                        [s.rate for s in streamers],
                        [s.actual for s in streamers]))
        if sustained and best is None:
            best = (width, height, fps)
        time.sleep(SETTLE)

    say()
    if any(r[7] and any(a and a != (r[1], r[2]) for a in r[7]) for r in results):
        say("  * the driver returned a different frame size than asked for")
        say()

    say("=" * 68)
    if best:
        width, height, fps = best
        say(f"  BOTH CAMERAS SUSTAIN  {width}x{height} @ {fps}fps")
        say("=" * 68)
        say()
        say("  Put this in swingreplay_config.json:")
        say(f'      "width": {width},')
        say(f'      "height": {height},')
        say(f'      "fps": {fps},')
        if wanted and (wanted[0], wanted[1], wanted[2]) != best:
            say()
            say(f"  Your app is currently asking for {wanted[0]}x{wanted[1]} "
                f"@ {wanted[2]}fps,")
            say("  which this pair can't hold. The app will fall back on its")
            say("  own, but setting it here means it stops trying.")
    else:
        worked = [r for r in results if r[4]]
        say("  NO MODE HELD UP WITH BOTH CAMERAS RUNNING")
        say("=" * 68)
        say()
        if worked:
            label, _, _, fps, _, _, rates, _ = worked[0]
            say(f"  They open together but the rate collapses - at {label} "
                f"they managed {', '.join(f'{r:.0f}' for r in rates)}fps.")
        else:
            say("  They won't even open together.")
        say()
        say("  That is the classic sign of two cameras sharing one USB")
        say("  controller. Each is fine alone; together there isn't enough")
        say("  bandwidth to go round.")
        say()
        say("  What actually fixes it:")
        say("   - put them on ports on OPPOSITE sides of the PC. Ports next")
        say("     to each other usually share a controller; front panel and")
        say("     rear panel usually don't.")
        say("   - no hubs, no extension through a monitor or keyboard")
        say("   - if the board won't cooperate, a USB 3.0 PCIe card gives")
        say("     one camera a controller of its own and reliably solves it")
    say()
    say(f"  This report was saved to {LOGFILE}")


def main():
    global _log
    try:
        _log = open(LOGFILE, "w", encoding="utf-8")
    except OSError:
        _log = None
    try:
        try:
            import cv2
        except ImportError:
            say("OpenCV isn't installed, so this can't look at your cameras.")
            say("Run INSTALL.bat first, then try again.")
            hold()
            return 1
        try:
            cv2.setLogLevel(0)
        except Exception:
            pass
        run(cv2)
    except Exception:
        say()
        say("Something went wrong. The details below are worth sending on:")
        say(traceback.format_exc())
    finally:
        if _log is not None:
            _log.close()
    hold()
    return 0


if __name__ == "__main__":
    sys.exit(main())
