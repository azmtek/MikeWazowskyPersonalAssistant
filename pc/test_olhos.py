import random

from olhos import Olho

CFG = {"OX": {"min": 50, "centro": 90, "max": 130, "inverter": False},
       "OY": {"min": 60, "centro": 90, "max": 120, "inverter": False},
       "PAL": {"aberta": 40, "fechada": 120}}


def rodar(o, segundos, rosto, t0=0.0):
    a, t = None, t0
    while t < t0 + segundos:
        a = o.atualizar(t, rosto)
        t += 0.05
    return a


def test_segue_rosto_dentro_dos_limites():
    o = Olho(CFG)
    assert abs(rodar(o, 3, (1.0, 0.0))["OX"] - 130) < 1
    assert abs(o.atualizar(3, (1.0, 0.0))["OY"] - 60) < 1
    assert abs(rodar(o, 3, (0.0, 1.0), 3)["OX"] - 50) < 1


def test_inverter():
    cfg = {**CFG, "OX": {**CFG["OX"], "inverter": True}}
    assert abs(rodar(Olho(cfg), 3, (1.0, 0.5))["OX"] - 50) < 1


def test_pisca_sozinho():
    random.seed(0)
    o = Olho(CFG, piscar_a_cada=(1, 2))
    fechadas = sum(o.atualizar(i * 0.05, (0.5, 0.5))["PAL"] == 120 for i in range(200))
    assert 3 <= fechadas <= 40


def test_dormindo_fica_fechado():
    o = Olho(CFG)
    o.dormindo = True
    assert o.atualizar(0, None)["PAL"] == 120
