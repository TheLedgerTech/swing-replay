"""Camera discovery: the slow-to-wake camera must not go missing.

Needs SwingReplay.py at the repository root (not published yet).
"""
import importlib.util
import os
import sys
import types
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- a fake cv2 that behaves like real USB cameras do -------------------
FRAME = np.zeros((480, 640, 3), np.uint8)


class FakeCap:
    """One camera. `wake` is how many reads it needs before it streams."""

    def __init__(self, index, backend, devices):
        self.index, self.backend = index, backend
        self.spec = devices.get((index, backend))
        self.reads = 0
        self.released = False

    def isOpened(self):
        return self.spec is not None

    def read(self):
        if self.spec is None:
            return False, None
        self.reads += 1
        if self.spec["wake"] is None:          # opens but never streams
            return False, None
        if self.reads >= self.spec["wake"]:
            return True, FRAME.copy()
        return False, None

    def get(self, _prop):
        return 30.0

    def set(self, *_a):
        return True

    def release(self):
        self.released = True


def build_fake_cv2(devices, opened_log):
    fake = types.ModuleType("cv2")
    fake.CAP_DSHOW, fake.CAP_MSMF, fake.CAP_ANY = 700, 1400, 0
    fake.CAP_PROP_FRAME_WIDTH = 3
    fake.CAP_PROP_FRAME_HEIGHT = 4
    fake.CAP_PROP_FPS = 5

    def video_capture(index, backend=0):
        opened_log.append((index, backend))
        return FakeCap(index, backend, devices)

    fake.VideoCapture = video_capture
    fake.resize = lambda img, size: np.zeros((size[1], size[0], 3), np.uint8)
    fake.cvtColor = lambda img, code: img
    fake.imwrite = lambda *a, **k: True
    fake.COLOR_BGR2RGB = 4
    return fake


def load_finder():
    """Pull _find_cameras out of the app without importing all of Tkinter."""
    import ast
    source = open(os.path.join(ROOT, "SwingReplay.py"), encoding="utf-8").read()
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_find_cameras":
            # drop the @staticmethod decorator so it can be exec'd standalone
            node.decorator_list = []
            module = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(module)
            namespace = {"cv2": sys.modules["cv2"], "sys": sys, "time": __import__("time")}
            exec(compile(module, "<extracted>", "exec"), namespace)
            return namespace["_find_cameras"]
    raise SystemExit("_find_cameras not found in SwingReplay.py")


def old_find_cameras(limit=8):
    """The previous implementation, for comparison."""
    cv2 = sys.modules["cv2"]
    found = []
    backend = cv2.CAP_DSHOW
    for i in range(limit):
        cap = cv2.VideoCapture(i, backend)
        if cap.isOpened():
            ok, frame = cap.read()
            if ok:
                found.append((i, frame))
        cap.release()
    return found


def run(title, devices):
    opened = []
    sys.modules["cv2"] = build_fake_cv2(devices, opened)
    sys.platform_backup = sys.platform
    finder = load_finder()
    new = finder(limit=6, tries=8, settle=0.0)
    old = old_find_cameras(limit=6)
    print(f"\n{title}")
    print(f"   old code found: {sorted(i for i, _ in old)}")
    print(f"   new code found: {sorted(i for i, _ in new)}")
    return sorted(i for i, _ in old), sorted(i for i, _ in new)


# Windows path is what matters; force it so both backends get tried.
_real_platform = sys.platform
sys.platform = "win32"

# 1. Two cameras. The second is slower to start, as the second camera on a
#    controller usually is.
old, new = run(
    "two cameras, the second slow to wake (3 reads)",
    {(0, 700): {"wake": 1}, (1, 700): {"wake": 3}})
assert new == [0, 1], new
assert old == [0], f"the old code was expected to miss camera 1, got {old}"
print("   -> the old code dropped camera 1; the new code keeps it")

# 2. A camera that only enumerates under Media Foundation.
old, new = run(
    "one camera visible only under Media Foundation",
    {(0, 700): {"wake": 1}, (1, 1400): {"wake": 2}})
assert new == [0, 1], new
assert old == [0], old
print("   -> DirectShow-only enumeration missed it entirely")

# 3. A camera held by another program: opens, never streams. Must not be
#    reported as working.
old, new = run(
    "a camera held by another program (opens, never streams)",
    {(0, 700): {"wake": 1}, (1, 700): {"wake": None}})
assert new == [0], new
print("   -> correctly not offered as a usable camera")

# 4. Nothing plugged in at all.
old, new = run("no cameras at all", {})
assert new == [] and old == []
print("   -> empty, no crash")

sys.platform = _real_platform
print("\nCAMERA DISCOVERY TESTS PASSED")
