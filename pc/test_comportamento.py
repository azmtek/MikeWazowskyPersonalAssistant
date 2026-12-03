import threading
import time

import numpy as np

import config
from comportamento import Comportamento
from olhos import Olho
from pico import Pico


class CameraFalsa:
    def __init__(self):
        self.modo = "olhos"
        self.rosto = None
        self.sorriso = False

    def rosto_recortado(self, idade_max=0.5):
        return self.rosto

    def sorrindo(self, segundos=0.6):
        return self.sorriso


class VozFalsa:
    def __init__(self):
        self.falas = []

    def falar(self, texto, levantar_mic=True):
        self.falas.append(texto)


class MikeFalso:
    def __init__(self):
        self.rodando, self.dormindo = True, False
        self.camera, self.voz = CameraFalsa(), VozFalsa()
        self.pico = Pico(falso=True)
        self.pico.mostrar = False
        self.olho = Olho(config.OLHO)
        self.acao = threading.Lock()


def test_cochila_e_acorda(monkeypatch):
    monkeypatch.setattr(config, "COCHILAR_APOS", 0.5)
    m = MikeFalso()
    c = Comportamento(m)
    c._ultimo_rosto = time.time() - 1
    c._passo()
    assert c.cochilando and m.olho.dormindo
    m.camera.rosto = np.zeros((200, 200), np.uint8)
    c._passo()
    assert not c.cochilando and not m.olho.dormindo
    assert m.voz.falas                         # falou alguma coisa ao acordar


def test_sorriso_comenta_uma_vez(monkeypatch):
    monkeypatch.setattr(config, "ACENAR_PARA_CONHECIDOS", False)
    m = MikeFalso()
    m.camera.rosto = np.zeros((200, 200), np.uint8)
    m.camera.sorriso = True
    c = Comportamento(m)
    c._passo()
    c._passo()
    assert len(m.voz.falas) == 1


def test_nao_age_ocupado_nem_dormindo(monkeypatch):
    monkeypatch.setattr(config, "ACENAR_PARA_CONHECIDOS", False)
    m = MikeFalso()
    m.camera.rosto = np.zeros((200, 200), np.uint8)
    m.camera.sorriso = True
    c = Comportamento(m)
    with m.acao:                               # Mike fazendo um comando
        c._passo()
    m.dormindo = True
    c._passo()
    assert m.voz.falas == []
