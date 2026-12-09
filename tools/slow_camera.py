"""
slow_camera.py - why is the camera slow, and why is the picture black?

Run this when Swing Replay says "Camera running very slow" or shows a
black panel. That message blames another app, which is only one of the
reasons, and not the most common one.

It opens each camera on its own, with nothing else running, and reports:

  - what mode the driver actually gave it, as opposed to what was asked
  - the frame rate it really sustains
  - how bright the picture is, and whether it is changing at all
  - whether forcing MJPG and a smaller size fixes the rate

A black picture at a low frame rate is usually the camera's own automatic
exposure: in a dim bay it winds the shutter open until the frame rate has
to drop to keep up. That is a camera setting, not a USB problem, and this
says so in as many words.

EASIEST WAY TO RUN IT
    Double-click SLOW-CAMERA.bat

Close Swing Replay first - a camera it is already holding cannot be
measured here.
"""

import os
import sys
import time
import traceback
from datetime import datetime

os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_VIDEOIO_DEBUG", "0")

LIMIT = 6            # camera slots to look at
SAMPLE = 45          # frames to measure over
WARMUP = 8           # frames discarded while the camera wakes up
DARK = 28            # mean level below this is "a black picture"
DIM = 70             # and below this is "very dark"
LOGFILE = "slow_camera_log.txt"
OUT = "slow_camera"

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


def fourcc_name(value):
    try:
        code = int(value)
    except (TypeError, ValueError):
        return "?"
    if code <= 0:
        return "?"
    letters = "".join(chr((code >> (8 * i)) & 0xFF) for i in range(4))
    return letters.strip() or "?"


def measure(cv2, cap, frames=SAMPLE):
    """Frame rate, brightness, and whether the picture is actually moving."""
    import numpy as np
    for _ in range(WARMUP):
        cap.read()
    levels, changed, last = [], 0, None
    start = time.perf_counter()
    got = 0
    while got < frames and time.perf_counter() - start < 12:
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        got += 1
        small = cv2.resize(frame, (64, 48))
        grey = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        levels.append(float(grey.mean()))
        if last is not None and float(np.abs(grey.astype(int) -
                                             last.astype(int)).mean()) > 1.2:
            changed += 1
        last = grey
    spent = time.perf_counter() - start
    if not got:
        return None
    return {
        "fps": got / spent if spent > 0 else 0.0,
        "level": sum(levels) / len(levels),
        "brightest": max(levels),
        "moving": changed,
        "frames": got,
        "last": frame,
    }


def describe(cv2, cap):
    return (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            cap.get(cv2.CAP_PROP_FPS),
            fourcc_name(cap.get(cv2.CAP_PROP_FOURCC)))


def exposure_notes(cv2, cap):
    """What the camera says about its own exposure. Often the whole story."""
    notes = []
    for name, prop in (("auto exposure", cv2.CAP_PROP_AUTO_EXPOSURE),
                       ("exposure", cv2.CAP_PROP_EXPOSURE),
                       ("gain", cv2.CAP_PROP_GAIN),
                       ("brightness", cv2.CAP_PROP_BRIGHTNESS)):
        try:
            value = cap.get(prop)
        except Exception:
            continue
        if value not in (0, -1) or name == "auto exposure":
            notes.append(f"{name} {value:g}")
    return "  ".join(notes) if notes else "(camera reports no exposure settings)"


def screen_note():
    """High-DPI screens make every redraw cost several times as much."""
    try:
        import tkinter as tk
    except ImportError:
        return None
    try:
        root = tk.Tk()
        root.withdraw()
        scaling = float(root.tk.call("tk", "scaling"))
        wide, tall = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
    except Exception:
        return None
    return scaling, wide, tall


def look_at(cv2, index, backend):
    cap = cv2.VideoCapture(index, backend)
    try:
        if not cap.isOpened():
            return None
        asked = describe(cv2, cap)
        result = measure(cv2, cap)
        if result is None:
            say(f"  [{index}] opens, but sends no picture at all")
            return None
        result["mode"] = asked
        result["exposure"] = exposure_notes(cv2, cap)

        width, height, claimed, codec = asked
        say(f"  [{index}] {width}x{height}  {codec}  "
            f"driver claims {claimed:.0f}fps")
        say(f"        actually sustains   {result['fps']:.1f} fps")
        say(f"        picture level       {result['level']:.0f} / 255"
            f"   (brightest frame {result['brightest']:.0f})")
        say(f"        frames that changed {result['moving']} of "
            f"{result['frames'] - 1}")
        say(f"        {result['exposure']}")

        # Would a smaller, compressed mode be faster? This is the single
        # change that fixes most slow cameras, so it is worth the seconds.
        if result["fps"] < 20:
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 60)
            retry = measure(cv2, cap, frames=30)
            if retry:
                got = describe(cv2, cap)
                say(f"        forced {got[0]}x{got[1]} {got[3]}: "
                    f"{retry['fps']:.1f} fps")
                result["retry"] = (retry["fps"], got)

        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, f"camera_{index}.jpg")
        try:
            cv2.imwrite(path, result["last"])
            say(f"        snapshot: {path}")
        except Exception:
            pass
        return result
    finally:
        cap.release()
        time.sleep(0.35)


def verdicts(results):
    """Say what is wrong, in the order worth acting on."""
    say()
    say("=" * 66)
    say("  WHAT THIS MEANS")
    say("=" * 66)
    if not results:
        say("  No camera could be opened. If Swing Replay is still running,")
        say("  close it and run this again.")
        return

    for index, r in results.items():
        say()
        say(f"  Camera {index}")
        slow = r["fps"] < 10
        dark = r["level"] < DARK
        frozen = r["moving"] <= 1

        if frozen and dark:
            say("   - The picture is black and never changes. The camera is")
            say("     handing over empty frames: check the lens cover, and")
            say("     that the cable is a DATA cable and not charge-only.")
        elif dark:
            say(f"   - The picture is nearly black (level {r['level']:.0f} of"
                f" 255).")
            if slow:
                say("     Together with the low frame rate this is almost")
                say("     always the camera's automatic exposure: in a dim")
                say("     bay it holds the shutter open longer and longer,")
                say("     and the frame rate has to fall to allow it.")
                say("     Turn a light on in the bay and run this again. If")
                say("     the rate jumps, that was it.")
            else:
                say("     Add light in the bay, or turn the camera's exposure")
                say("     up in its own software.")
        elif slow:
            say(f"   - Only {r['fps']:.1f} fps, but the picture is fine.")
            retry = r.get("retry")
            if retry and retry[0] > r["fps"] * 1.5:
                got = retry[1]
                say(f"     At {got[0]}x{got[1]} {got[3]} it managed "
                    f"{retry[0]:.1f} fps instead.")
                say("     Put this in swingreplay_config.json:")
                say(f'         "width": {got[0]},')
                say(f'         "height": {got[1]},')
            else:
                say("     A smaller mode did not help, so this is the USB")
                say("     bus or the driver. Move the camera to a port on")
                say("     the other side of the PC, with no hub in between.")
        else:
            say(f"   - Fine: {r['fps']:.1f} fps, picture level "
                f"{r['level']:.0f}.")

    screen = screen_note()
    if screen:
        scaling, wide, tall = screen
        say()
        say(f"  Screen: {wide}x{tall}, Tk scaling {scaling:.2f}")
        if scaling > 1.5 or wide >= 2560:
            say("   - This is a large or high-DPI screen. Swing Replay")
            say("     rebuilds both pictures every frame at window size, so")
            say("     a big window costs several times what a small one")
            say("     does. If the app itself feels slow, try it in a")
            say("     smaller window before blaming the camera.")


def run(cv2):
    say("=" * 66)
    say("  Slow camera check")
    say(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}   "
        f"python {sys.version.split()[0]}   opencv {cv2.__version__}")
    say("=" * 66)
    say()
    say("  Close Swing Replay first - a camera it is holding cannot be")
    say("  measured here.")
    say()
    backend = (cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY)
    results = {}
    for index in range(LIMIT):
        found = look_at(cv2, index, backend)
        if found:
            results[index] = found
            say()
    verdicts(results)
    say()
    say(f"  This report was saved to {LOGFILE}")
    say(f"  The snapshots are in the '{OUT}' folder - open them, they show")
    say("  exactly what the app is being given.")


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
