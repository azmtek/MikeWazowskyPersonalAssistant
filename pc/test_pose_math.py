import numpy as np
import pose_math as pm


def body(r_elbow, r_wrist):
    """Synthetic MediaPipe world landmarks of a person facing the camera
    (x right in image, y down, -z toward the camera). Person's right side = image left (-x)."""
    w = np.zeros((33, 3))
    w[pm.L_SHOULDER] = [0.2, 0.0, 0.0]
    w[pm.R_SHOULDER] = [-0.2, 0.0, 0.0]
    w[pm.L_HIP] = [0.15, 0.5, 0.0]
    w[pm.R_HIP] = [-0.15, 0.5, 0.0]
    w[pm.R_ELBOW] = np.array(w[pm.R_SHOULDER]) + r_elbow
    w[pm.R_WRIST] = w[pm.R_ELBOW] + r_wrist
    w[pm.L_ELBOW] = [0.2, 0.3, 0]
    w[pm.L_WRIST] = [0.2, 0.6, 0]
    return w


def test_hanging():
    f, a, e = pm.arm_angles(body([0, 0.3, 0], [0, 0.3, 0]))
    assert abs(f) < 1 and abs(a) < 1 and abs(e) < 1


def test_forward_horizontal_elbow_straight():
    f, a, e = pm.arm_angles(body([0, 0, -0.3], [0, 0, -0.3]))
    assert abs(f - 90) < 1 and abs(a) < 1 and abs(e) < 1


def test_side_raise_and_elbow_90():
    f, a, e = pm.arm_angles(body([-0.3, 0, 0], [0, 0.3, 0]))
    assert abs(a - 90) < 1
    assert abs(e - 90) < 1


def test_finger_curl_open_closed():
    h = np.zeros((21, 3))
    for name, (m, p, t) in pm.FINGERS.items():
        h[m] = [0, -1, 0]; h[p] = [0, -2, 0]; h[t] = [0, -3, 0]
    h[1] = [0, 0, 0]
    assert all(v < 0.05 for v in pm.finger_curls(h).values())
    h2 = h.copy()
    h2[6] = [0, -1, -1]; h2[8] = [0, 0, -1]          # index folded
    c = pm.finger_curls(h2)
    assert c["index"] > 0.8 and c["middle"] < 0.05


def test_to_servos_clamped_and_proportional():
    s = pm.to_servos(pm.HumanArm(flexion=500, abduction=-20, elbow=45, curl={k: 1.0 for k in pm.FINGERS}))
    assert s["S1"] == 170 and s["S2"] == 10 and abs(s["S3"] - 40.5) < 0.01
    assert s["F1"] == 150


def test_format():
    assert pm.format_cmd({"S1": 90.4, "F2": 10}) == "S1=90 F2=10\n"
