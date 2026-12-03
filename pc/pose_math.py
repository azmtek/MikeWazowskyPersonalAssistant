"""Pure geometry: human arm/hand landmarks -> joint angles -> Mike servo angles.

Kept free of OpenCV/MediaPipe so it can be unit tested and later replaced by a trained model
(anything that outputs the same `HumanArm` works with `to_servos`).
"""
from dataclasses import dataclass
import numpy as np

# MediaPipe Pose landmark ids
L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST, L_HIP, R_HIP = 11, 12, 13, 14, 15, 16, 23, 24
# MediaPipe Hands landmark ids
WRIST = 0
FINGERS = {  # (mcp, pip, tip)
    "thumb": (2, 3, 4),
    "index": (5, 6, 8),
    "middle": (9, 10, 12),
    "ring": (13, 14, 16),
    "pinky": (17, 18, 20),
}


@dataclass
class HumanArm:
    flexion: float = 0.0      # deg, upper arm forward (+) / backward (-) from hanging
    abduction: float = 0.0    # deg, upper arm out to the side from hanging
    elbow: float = 0.0        # deg, 0 = straight, 90 = right angle
    curl: dict = None         # finger -> 0 (open) .. 1 (closed)


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def arm_angles(world, side="right"):
    """world: (33,3) array of MediaPipe pose_world_landmarks (metres, y down, z toward camera-ish).
    Returns (flexion, abduction, elbow) in degrees for the chosen human arm."""
    w = np.asarray(world, float)
    if side == "right":
        sh, el, wr, other_sh = w[R_SHOULDER], w[R_ELBOW], w[R_WRIST], w[L_SHOULDER]
    else:
        sh, el, wr, other_sh = w[L_SHOULDER], w[L_ELBOW], w[L_WRIST], w[R_SHOULDER]
    mid_sh = (w[L_SHOULDER] + w[R_SHOULDER]) / 2
    mid_hip = (w[L_HIP] + w[R_HIP]) / 2
    down = _unit(mid_hip - mid_sh)                      # torso "down"
    out = _unit(sh - other_sh)                          # lateral, pointing away from the body on this side
    out = _unit(out - down * np.dot(out, down))
    fwd = _unit(np.cross(down, out)) if side == "right" else _unit(np.cross(out, down))
    # make "forward" point toward the camera side of the person (MediaPipe: -z is toward camera)
    if fwd[2] > 0:
        fwd = -fwd
    u = _unit(el - sh)
    f = _unit(wr - el)
    flexion = np.degrees(np.arctan2(np.dot(u, fwd), np.dot(u, down)))
    abduction = np.degrees(np.arctan2(np.dot(u, out), np.hypot(np.dot(u, down), np.dot(u, fwd))))
    elbow = np.degrees(np.arccos(np.clip(np.dot(u, f), -1, 1)))
    return float(flexion), float(abduction), float(elbow)


def finger_curls(hand):
    """hand: (21,3) MediaPipe hand landmarks. Returns finger -> curl 0..1 from the bend at the
    MCP+PIP joints (scale independent)."""
    h = np.asarray(hand, float)
    out = {}
    for name, (mcp, pip, tip) in FINGERS.items():
        base = _unit(h[mcp] - h[WRIST]) if name != "thumb" else _unit(h[mcp] - h[1])
        a = _unit(h[pip] - h[mcp])
        b = _unit(h[tip] - h[pip])
        bend = np.degrees(np.arccos(np.clip(np.dot(base, a), -1, 1))) + np.degrees(np.arccos(np.clip(np.dot(a, b), -1, 1)))
        full = 120.0 if name == "thumb" else 200.0
        out[name] = float(np.clip(bend / full, 0.0, 1.0))
    return out


# ---------------------------------------------------------------- human -> Mike mapping
# Mike's joints have a smaller range than a human arm; GAIN < 1 keeps motions proportional
# but never exaggerated. HOME/SIGN let you fix direction after assembly without touching code.
CFG = {
    "S1": dict(home=90, sign=+1, gain=0.8, lo=10, hi=170),   # flexion
    "S2": dict(home=10, sign=+1, gain=0.8, lo=0, hi=110),    # abduction
    "S3": dict(home=0, sign=+1, gain=0.9, lo=0, hi=100),     # elbow
    "F1": dict(home=0, sign=+1, range=150),                  # index
    "F2": dict(home=0, sign=+1, range=150),                  # middle
    "F3": dict(home=0, sign=+1, range=150),                  # ring+pinky
    "F4": dict(home=0, sign=+1, range=150),                  # thumb
}
FINGER_MAP = {"F1": ("index",), "F2": ("middle",), "F3": ("ring", "pinky"), "F4": ("thumb",)}


def _lin(c, v):
    return float(np.clip(c["home"] + c["sign"] * c["gain"] * v, c["lo"], c["hi"]))


def to_servos(arm: HumanArm, cfg=CFG):
    s = {
        "S1": _lin(cfg["S1"], arm.flexion),
        "S2": _lin(cfg["S2"], max(0.0, arm.abduction)),
        "S3": _lin(cfg["S3"], arm.elbow),
    }
    if arm.curl:
        s.update(curls_to_fingers(arm.curl, cfg))
    return s


def curls_to_fingers(curl, cfg=CFG):
    """finger -> curl 0..1  ->  {"F1": angle, ...} (only the hand, no arm)."""
    s = {}
    for k, fingers in FINGER_MAP.items():
        c = np.mean([curl[f] for f in fingers])
        cc = cfg[k]
        v = cc["home"] + cc["sign"] * cc["range"] * c
        s[k] = float(np.clip(v, 0, 180))
    return s


class Smoother:
    """Exponential smoothing + dead band so the servos do not jitter."""

    def __init__(self, alpha=0.35, deadband=1.5):
        self.alpha, self.deadband, self.state = alpha, deadband, {}

    def __call__(self, d):
        out = {}
        for k, v in d.items():
            p = self.state.get(k, v)
            n = p + self.alpha * (v - p)
            if abs(n - p) < self.deadband and k in self.state:
                n = p
            self.state[k] = n
            out[k] = round(n, 1)
        return out


def format_cmd(d):
    return " ".join(f"{k}={v:.0f}" for k, v in d.items()) + "\n"
