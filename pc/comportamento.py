"""O que o Mike faz sozinho, sem ninguem pedir (roda em paralelo com a voz):

* reconhece um rosto conhecido -> acena e fala "Oi, <nome>!"
* voce sorri -> ele pisca e comenta
* ninguem aparece por um tempo -> ele cochila (fecha o olho); quando alguem aparece, acorda

So age quando o Mike esta livre: nao interrompe um comando, nao age dormindo ("Mike, dorme")
nem nos modos de camera que usam a mao/braco. Liga e desliga cada coisa no config.py.
"""
import random
import threading
import time
from collections import deque

import config

FRASES_SORRISO = [
    "Que sorriso bonito! Quase tão bonito quanto o meu.",
    "Esse sorriso aí eu gostei!",
    "Sorriu pra mim? Tô vendo, hein.",
    "Sorriso detectado. Nível de fofura: alto.",
    "Assim você me deixa sem graça.",
]
FRASES_ACORDAR = ["Opa! Eu não estava dormindo, juro.", "Hum? Ah, oi! Chegou gente!", "Acordei! O que eu perdi?"]


class Comportamento(threading.Thread):
    def __init__(self, m):
        super().__init__(daemon=True)
        self.m = m
        self.cochilando = False
        self._ultimo_rosto = time.time()
        self._ultimo_sorriso = 0.0
        self._cumprimentados = {}                  # nome -> quando
        self._votos = deque(maxlen=6)
        self._reconhecedor = None
        self._ultima_checagem = 0.0

    # ---------------------------------------------------------------- chamado pelo mike.py
    def acordar(self, falar=False):
        if not self.cochilando:
            return
        self.cochilando = False
        self._ultimo_rosto = time.time()
        if not self.m.dormindo:
            self.m.olho.dormindo = False
        self.m.olho.piscar(time.time(), 2)
        self.m.pico.cor("verde")
        print("[mike] acordou do cochilo")
        if falar:
            self._falar(random.choice(FRASES_ACORDAR))

    # ---------------------------------------------------------------- laco
    def run(self):
        while self.m.rodando:
            time.sleep(0.25)
            try:
                self._passo()
            except Exception as e:                   # nunca derruba o Mike por causa disso
                print("[comportamento] erro:", e)
                time.sleep(2)

    def _passo(self):
        m, cam, agora = self.m, self.m.camera, time.time()
        if cam is None or m.dormindo:
            self.cochilando = False
            return
        if cam.modo != "olhos":
            self._ultimo_rosto = agora
            return
        rosto = cam.rosto_recortado(1.0)
        if rosto is not None:
            self._ultimo_rosto = agora

        # cochilo
        if self.cochilando:
            if rosto is not None:
                self._com_trava(lambda: self.acordar(falar=True), esperar=False) or self.acordar()
            return
        if config.COCHILAR_APOS and agora - self._ultimo_rosto > config.COCHILAR_APOS:
            self.cochilando = True
            m.olho.dormindo = True
            m.pico.cor("apagado")
            print("[mike] ninguem por perto, cochilando...")
            return

        # rosto conhecido -> acena
        if config.ACENAR_PARA_CONHECIDOS and rosto is not None and agora - self._ultima_checagem > 0.4:
            self._ultima_checagem = agora
            self._reconhecer(rosto, agora)

        # sorriso
        if (config.REAGIR_AO_SORRISO and cam.sorrindo()
                and agora - self._ultimo_sorriso > config.SORRISO_INTERVALO):
            if self._com_trava(self._reagir_sorriso):
                self._ultimo_sorriso = time.time()

    def _reconhecer(self, rosto, agora):
        if self._reconhecedor is None:
            import rostos
            self._reconhecedor = rostos.Reconhecedor()
        self._votos.append(self._reconhecedor.nome(rosto))
        nomes = [n for n in self._votos if n]
        if not nomes:
            return
        nome = max(set(nomes), key=nomes.count)
        if nomes.count(nome) < 4:                    # precisa ver a mesma pessoa varias vezes
            return
        if agora - self._cumprimentados.get(nome, -1e9) < config.CUMPRIMENTAR_DE_NOVO_APOS:
            return
        if self._com_trava(lambda: self._cumprimentar(nome)):
            self._cumprimentados[nome] = time.time()
            self._votos.clear()

    # ---------------------------------------------------------------- acoes
    def _cumprimentar(self, nome):
        from habilidades import acenar
        print(f"[mike] reconheci {nome}")
        self.m.pico.cor("rosa")
        threading.Thread(target=acenar, args=(self.m, "", False), daemon=True).start()
        self._falar(random.choice([f"Oi, {nome.capitalize()}!", f"Olha quem chegou! Oi, {nome.capitalize()}!",
                                   f"{nome.capitalize()}! Que bom te ver."]))
        time.sleep(1.5)

    def _reagir_sorriso(self):
        self.m.olho.piscar(time.time(), 2)
        self.m.pico.arcoiris()
        self._falar(random.choice(FRASES_SORRISO))

    def _falar(self, texto):
        self.m.voz.falar(texto, levantar_mic=False)

    def _com_trava(self, acao, esperar=False):
        """Roda `acao` so se o Mike nao estiver fazendo outra coisa. Devolve True se rodou."""
        trava = self.m.acao
        if not trava.acquire(blocking=esperar):
            return False
        try:
            acao()
            return True
        finally:
            trava.release()
