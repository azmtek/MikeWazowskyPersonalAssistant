"""Gestos da mao: ler a sua mao (pedra/papel/tesoura, quantos dedos) e montar a mao do Mike.

Nao depende da camera nem do Pico (da para testar com pytest).
`curl` e o que pose_math.finger_curls devolve: dedo -> 0 (esticado) .. 1 (fechado).
"""
import random

import pose_math as pm

ESTICADO = 0.45          # curl abaixo disso = dedo esticado
ESTICADO_POLEGAR = 0.40
JOGADAS = ("pedra", "papel", "tesoura")
GANHA_DE = {"pedra": "tesoura", "papel": "pedra", "tesoura": "papel"}


def esticados(curl):
    """Quais dedos estao esticados."""
    out = set()
    for dedo, c in curl.items():
        if c < (ESTICADO_POLEGAR if dedo == "thumb" else ESTICADO):
            out.add(dedo)
    return out


def contar_dedos(curl):
    """Quantos dedos levantados (0 a 5)."""
    return len(esticados(curl))


def jogada(curl):
    """'pedra', 'papel', 'tesoura' ou None (nao deu para saber). O polegar nao conta (e dificil de ler)."""
    e = esticados(curl) - {"thumb"}
    if not e:
        return "pedra"
    if e == {"index", "middle"}:
        return "tesoura"
    if len(e) >= 3:
        return "papel"
    return None                # meio caminho: provavelmente abrindo ou fechando a mao


def vencedor(mike, voce):
    """'mike', 'voce' ou 'empate'."""
    if mike == voce:
        return "empate"
    return "mike" if GANHA_DE[mike] == voce else "voce"


def mais_votado(lista):
    lista = [x for x in lista if x is not None]
    if not lista:
        return None
    return max(set(lista), key=lista.count)


# ---------------------------------------------------------------- mao do Mike
def _aberto(k):
    return float(pm.CFG[k]["home"])


def _fechado(k):
    c = pm.CFG[k]
    return float(min(180, max(0, c["home"] + c["sign"] * c["range"])))


def mao(abertos):
    """abertos: servos de dedo esticados (ex. {"F1", "F2"}). Devolve {"F1": angulo, ...}."""
    return {k: (_aberto(k) if k in abertos else _fechado(k)) for k in ("F1", "F2", "F3", "F4")}


def mao_jogada(nome):
    return mao({"pedra": set(), "papel": {"F1", "F2", "F3", "F4"}, "tesoura": {"F1", "F2"}}[nome])


ORDEM_CONTAR = ("F1", "F2", "F3", "F4")     # 1 = indicador, 2 = + medio, 3 = + anelar/minimo, 4 = + polegar


def mao_numero(n):
    """Mike mostra n dedos (0 a 4: ele tem 4 dedos nessa mao)."""
    n = max(0, min(4, int(n)))
    return mao(set(ORDEM_CONTAR[:n]))


def mike_escolhe():
    return random.choice(JOGADAS)
