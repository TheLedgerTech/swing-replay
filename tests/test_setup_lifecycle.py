"""Setup must free the cameras before looking for them, and give them back.

Needs SwingReplay.py at the repository root (not published yet).
"""
import os
import sys
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
sys.argv = [os.path.join(ROOT, "SwingReplay.py")]
import SwingReplay as SR            # noqa: E402

root = tk.Tk()
root.withdraw()

calls = []


current = {}


class Stub:
    """Just enough app to drive _open_setup."""
    root = root

    def __init__(self):
        self.cameras = ["a camera worker"]
        self.cfg = dict(SR.DEFAULTS)
        current["app"] = self

    def _stop_capture(self):
        calls.append("stop")
        self.cameras = []

    def _start_capture(self):
        calls.append("start")
        self.cameras = ["a camera worker"]

    _open_setup = SR.SwingReplayApp._open_setup
    _apply_setup = SR.SwingReplayApp._apply_setup


# Replace the real dialog: we are testing the lifecycle, not the widgets.
made = {}


class FakeDialog(tk.Toplevel):
    def __init__(self, parent, cfg, on_save):
        super().__init__(parent)
        self.withdraw()
        made["dialog"] = self
        made["on_save"] = on_save
        made["cameras_at_open"] = list(Stub.cameras)


real_dialog = SR.SetupDialog
SR.SetupDialog = FakeDialog

# --- 1. cameras must be released before the picker runs -----------------
app = Stub()
app._open_setup()
root.update()
print("cameras held while Setup enumerates:", made["cameras_at_open"])
assert made["cameras_at_open"] == [], \
    "cameras were still streaming - the picker would miss them"
assert calls == ["stop"], calls
print("   -> capture stopped first")

# --- 2. dismissing Setup without saving must give them back -------------
made["dialog"].destroy()
root.update()
print("after closing without saving:", calls)
assert calls == ["stop", "start"], calls
print("   -> capture restarted on cancel")

# --- 3. saving restarts capture exactly once ----------------------------
calls.clear()
app = Stub()
app._open_setup()
root.update()
saved = {}
SR.save_config = lambda cfg: saved.update({"written": True})
made["on_save"](dict(SR.DEFAULTS))
made["dialog"].destroy()
root.update()
print("after saving:", calls, "config written:", saved.get("written", False))
assert calls.count("start") == 1, f"expected one restart, got {calls}"
assert saved.get("written"), "settings were not saved"
print("   -> capture restarted once, settings saved")

# --- 4. with no cameras running, nothing to stop or restart -------------
calls.clear()


class Idle(Stub):
    cameras = []


app = Idle()
app._open_setup()
root.update()
made["dialog"].destroy()
root.update()
print("with nothing running:", calls or "no capture calls")
assert calls == [], calls
print("   -> left alone, as it should be")

SR.SetupDialog = real_dialog
root.destroy()
print("\nSETUP LIFECYCLE TESTS PASSED")
