"""Logica do olho: seguir o rosto, piscar sozinho, olhar em volta quando nao ve ninguem.

Nao depende da camera nem do Pico (da para testar). A cada quadro:
    angulos = olho.atualizar(agora, rosto)   # rosto = (x, y) de 0 a 1 na imagem, ou None
    pico.mover(**angulos)
"""
import random


class Olho:
    def __init__(self, cfg, piscar_a_cada=(2.5, 6.0), suavizar=0.35):
        self.cfg = cfg                      # config.OLHO
        self.piscar_a_cada = piscar_a_cada
        self.suavizar = suavizar
        self.x = 0.5                        # para onde o olho aponta (0..1, 0.5 = centro)
        self.y = 0.5
        self.dormindo = False
        self.sem_piscar = False             # True = nao pisca sozinho (duelo de olhar)
        self.forcado = None                 # (x, y, ate_quando) para olhar num lugar de proposito
        self._proxima_piscada = None
        self._janelas = []                  # [(inicio, fim)] em que a palpebra fica fechada
        self._ultimo_rosto = -999.0
        self._alvo_passeio = (0.5, 0.5)
        self._proximo_passeio = 0.0

    # ---------------------------------------------------------------- comandos
    def piscar(self, agora, vezes=1):
        self._janelas = [(agora + i * 0.3, agora + i * 0.3 + 0.15) for i in range(vezes)]

    def olhar(self, agora, x, y, segundos=1.0):
        self.forcado = (x, y, agora + segundos)

    # ---------------------------------------------------------------- por quadro
    def atualizar(self, agora, rosto=None):
        if self._proxima_piscada is None:
            self._agendar(agora)

        # para onde olhar
        if self.forcado and agora < self.forcado[2]:
            alvo = self.forcado[:2]
        elif rosto is not None:
            self._ultimo_rosto = agora
            alvo = rosto
        elif agora - self._ultimo_rosto < 2.0:
            alvo = (self.x, self.y)                     # perdeu o rosto agora: espera um pouco
        else:
            if agora >= self._proximo_passeio:          # ninguem: passeia com o olhar
                self._alvo_passeio = (random.uniform(0.25, 0.75), random.uniform(0.35, 0.65))
                self._proximo_passeio = agora + random.uniform(1.5, 3.5)
            alvo = self._alvo_passeio
        self.x += self.suavizar * (alvo[0] - self.x)
        self.y += self.suavizar * (alvo[1] - self.y)

        # piscar
        if self.sem_piscar:
            self._agendar(agora)
        elif agora >= self._proxima_piscada:
            self.piscar(agora, 2 if random.random() < 0.15 else 1)   # as vezes pisca duas vezes
            self._agendar(agora)
        fechado = any(a <= agora < b for a, b in self._janelas)

        pal = self.cfg["PAL"]
        return {
            "OX": self._mapear("OX", self.x),
            "OY": self._mapear("OY", self.y),
            "PAL": pal["fechada"] if (fechado or self.dormindo) else pal["aberta"],
        }

    # ---------------------------------------------------------------- ajudantes
    def _agendar(self, agora):
        self._proxima_piscada = agora + random.uniform(*self.piscar_a_cada)

    def _mapear(self, nome, v):
        c = self.cfg[nome]
        if c.get("inverter"):
            v = 1.0 - v
        v = min(1.0, max(0.0, v))
        if v >= 0.5:
            return c["centro"] + (v - 0.5) * 2 * (c["max"] - c["centro"])
        return c["centro"] - (0.5 - v) * 2 * (c["centro"] - c["min"])
