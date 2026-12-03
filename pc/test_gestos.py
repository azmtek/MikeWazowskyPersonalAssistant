import gestos as g
import pose_math as pm

ABERTA = {"thumb": 0.1, "index": 0.05, "middle": 0.05, "ring": 0.1, "pinky": 0.1}
FECHADA = {"thumb": 0.7, "index": 0.9, "middle": 0.9, "ring": 0.9, "pinky": 0.85}
TESOURA = {"thumb": 0.7, "index": 0.1, "middle": 0.1, "ring": 0.9, "pinky": 0.9}


def test_jogadas():
    assert g.jogada(FECHADA) == "pedra"
    assert g.jogada(ABERTA) == "papel"
    assert g.jogada(TESOURA) == "tesoura"


def test_contar_dedos():
    assert g.contar_dedos(ABERTA) == 5
    assert g.contar_dedos(FECHADA) == 0
    assert g.contar_dedos(TESOURA) == 2


def test_vencedor():
    assert g.vencedor("pedra", "tesoura") == "mike"
    assert g.vencedor("pedra", "papel") == "voce"
    assert g.vencedor("papel", "papel") == "empate"


def test_mao_do_mike():
    fechado = pm.CFG["F1"]["home"] + pm.CFG["F1"]["range"]
    assert g.mao_jogada("pedra") == {k: fechado for k in ("F1", "F2", "F3", "F4")}
    assert g.mao_jogada("papel") == {k: 0 for k in ("F1", "F2", "F3", "F4")}
    t = g.mao_jogada("tesoura")
    assert t["F1"] == t["F2"] == 0 and t["F3"] == t["F4"] == fechado
    assert sum(v == 0 for v in g.mao_numero(3).values()) == 3
    assert g.mao_numero(9) == g.mao_numero(4)


def test_mais_votado():
    assert g.mais_votado(["pedra", None, "papel", "pedra"]) == "pedra"
    assert g.mais_votado([None, None]) is None


def test_curl_de_mao_reta_e_fechada():
    import numpy as np
    reta = np.zeros((21, 3))
    for i in range(21):
        reta[i] = [0, -0.01 * i, 0]          # tudo numa linha: dedos esticados
    assert g.contar_dedos(pm.finger_curls(reta)) >= 4


def test_jogos_numero_e_poses():
    import numpy as np
    import jogos
    assert jogos.numero_do_texto("acho que 17") == 17
    assert jogos.numero_do_texto("vinte e cinco") == 25
    assert jogos.numero_do_texto("sei la") is None
    pts = np.full((33, 2), 0.5)
    pts[jogos.OMBRO_E] = [0.6, 0.4]
    pts[jogos.OMBRO_D] = [0.4, 0.4]
    pts[jogos.PULSO_E] = [0.65, 0.7]
    pts[jogos.PULSO_D] = [0.35, 0.7]
    assert jogos.pose_ok("baixo", pts)
    pts[jogos.PULSO_D] = [0.35, 0.2]
    assert jogos.pose_ok("direita", pts) and not jogos.pose_ok("duas", pts)
    pts[jogos.PULSO_E] = [0.65, 0.2]
    assert jogos.pose_ok("duas", pts)
    pts[jogos.PULSO_E] = [0.85, 0.4]
    pts[jogos.PULSO_D] = [0.15, 0.4]
    assert jogos.pose_ok("abrir", pts)
