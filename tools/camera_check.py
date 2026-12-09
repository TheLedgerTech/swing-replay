"""
camera_check.py - what cameras does Windows actually give us?

Run this when Setup shows fewer cameras than you have plugged in.

It probes every camera index under both Windows video backends, waits for
each one to start streaming, and reports what it finds. It saves a snapshot
from each working camera so you can tell which is which, and writes
everything to camera_check_log.txt so it can be read afterwards or sent on.

EASIEST WAY TO RUN IT
    Double-click CAMERA-CHECK.bat

That keeps the window open at the end. Double-clicking this .py file
directly will run it and then close the window instantly, which looks like
nothing happened.

Close SwingReplay first. A camera that is already streaming cannot be
opened a second time, so leaving the app running will hide the very
cameras you are trying to find.
"""

import os
import sys
import time
import traceback
from datetime import datetime

# Probing an index with nothing on it makes OpenCV shout. That is expected
# here, so keep it quiet or the real answer scrolls off the screen.
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_VIDEOIO_DEBUG", "0")

LIMIT = 10          # how many indices to probe
TRIES = 8           # reads to attempt before giving up on an index
GAP = 0.12          # between reads, while the camera starts up
SETTLE = 0.3        # after releasing a device, before probing the next
OUT = "camera_check"
LOGFILE = "camera_check_log.txt"

# Work beside this file, not wherever the shell happened to be.
HERE = os.path.dirname(os.path.abspath(__file__))
try:
    os.chdir(HERE)
except OSError:
    pass

_log = None


def say(line=""):
    """Print and record, so the result survives the window closing."""
    print(line, flush=True)
    if _log is not None:
        _log.write(line + "\n")
        _log.flush()


def hold(message="Press Enter to close this window."):
    """Keep the console up. Without this, double-clicking looks like a no-op."""
    print()
    try:
        input(message)
    except (EOFError, KeyboardInterrupt):
        pass


def backends(cv2):
    if sys.platform.startswith("win"):
        return [("DirectShow", cv2.CAP_DSHOW), ("Media Foundation", cv2.CAP_MSMF)]
    return [("default", cv2.CAP_ANY)]


def probe(cv2, index, backend_id):
    """Open one camera and wait for it to actually produce a frame.

    The first read on a freshly opened USB camera nearly always fails - it
    hasn't started streaming yet. A single read is why cameras go missing.
    """
    cap = cv2.VideoCapture(index, backend_id)
    try:
        if not cap.isOpened():
            return None, None, 0
        for attempt in range(TRIES):
            ok, frame = cap.read()
            if ok and frame is not None:
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = cap.get(cv2.CAP_PROP_FPS)
                return frame, (width, height, fps), attempt + 1
            time.sleep(GAP)
        return None, None, TRIES      # opened, but never streamed
    finally:
        cap.release()


def run(cv2):
    os.makedirs(OUT, exist_ok=True)
    say("=" * 64)
    say("  Camera check")
    say(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}   python {sys.version.split()[0]}")
    say(f"  folder: {HERE}")
    say("=" * 64)
    say()
    say("  Close SwingReplay before trusting these results - a camera")
    say("  it is already using cannot be opened again here.")
    say()
    say(f"  Probing {LIMIT} camera slots. This takes a few seconds...")
    say()

    working, opened_but_silent = [], []

    for index in range(LIMIT):
        for name, backend_id in backends(cv2):
            frame, info, attempts = probe(cv2, index, backend_id)
            if frame is not None:
                width, height, fps = info
                reported = f"{fps:.0f}fps" if fps and fps > 0 else "fps not reported"
                say(f"  [{index}] WORKS  via {name}")
                say(f"       {width}x{height}, {reported}, "
                    f"ready after {attempts} read(s)")
                path = os.path.join(OUT, f"camera_{index}.jpg")
                try:
                    cv2.imwrite(path, frame)
                    say(f"       snapshot: {path}")
                except Exception as exc:
                    say(f"       (couldn't save a snapshot: {exc})")
                working.append((index, name, width, height))
                time.sleep(SETTLE)
                break
            if attempts:      # it opened but never produced a picture
                say(f"  [{index}] opened via {name} but sent no picture")
                opened_but_silent.append((index, name))
                time.sleep(SETTLE)
                break

    say()
    say("=" * 64)
    say(f"  {len(working)} working camera(s)")
    say("=" * 64)
    for index, name, width, height in working:
        say(f"    index {index}  -  {width}x{height}  ({name})")

    if opened_but_silent:
        say()
        say("  These opened but never sent a picture:")
        for index, name in opened_but_silent:
            say(f"    index {index} ({name})")
        say("  Usually means another program is holding the camera, or")
        say("  it needs more USB bandwidth than the port can give.")

    say()
    if len(working) >= 2:
        say("  Two or more cameras are visible to Windows, so if Setup")
        say("  shows only one, the app is at fault, not the hardware.")
        say(f"  Open the snapshots in the '{OUT}' folder to see which")
        say("  index is which camera.")
    elif len(working) == 1:
        say("  Only one camera is reachable. Before blaming the app:")
        say("   - is the second camera plugged in and its light on?")
        say("   - try its cable and port on the camera that DOES work,")
        say("     to tell a dead camera from a dead port")
        say("   - move it to a port on the other side of the PC (front")
        say("     and rear panels are usually different controllers)")
        say("   - avoid USB hubs; plug straight into the PC")
    else:
        say("  No cameras reachable at all. Most likely SwingReplay is still")
        say("  running and holding them - close it and run this again.")
        say("  If it isn't running, check Windows Settings > Privacy >")
        say("  Camera and make sure desktop apps are allowed to use it.")
    say()
    say(f"  This report was saved to {LOGFILE}")


def main():
    global _log
    try:
        _log = open(LOGFILE, "w", encoding="utf-8")
    except OSError:
        _log = None            # read-only folder; carry on without a log

    try:
        try:
            import cv2
        except ImportError:
            say("OpenCV isn't installed, so this can't look at your cameras.")
            say()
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
