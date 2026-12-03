"""Reconhecer pessoas pelo rosto (LBPH do OpenCV, offline).

As fotos ficam em dados/rostos/<nome>/ e o modelo treinado em dados/rostos/modelo.yml.
Usa os rostos que a camera ja esta achando (camera.rosto_recortado()), entao nao abre a camera de novo.
"""
import json
import os
import time

import cv2
import numpy as np

import config

PASTA = os.path.join(config.PASTA_DADOS, "rostos")
MODELO = os.path.join(PASTA, "modelo.yml")
NOMES = os.path.join(PASTA, "nomes.json")
LIMITE = 75          # distancia maxima para aceitar (menor = mais exigente)


def _novo():
    if not hasattr(cv2, "face"):
        raise RuntimeError("Falta o opencv-contrib-python (pip install opencv-contrib-python)")
    return cv2.face.LBPHFaceRecognizer_create()


def capturar(camera, nome, quantidade=30, intervalo=0.15, tempo_max=20):
    """Guarda `quantidade` fotos do rosto. Devolve quantas conseguiu."""
    pasta = os.path.join(PASTA, nome.lower())
    os.makedirs(pasta, exist_ok=True)
    feitas, inicio, ultimo = 0, time.time(), None
    while feitas < quantidade and time.time() - inicio < tempo_max:
        r = camera.rosto_recortado()
        if r is not None and (ultimo is None or not np.array_equal(r, ultimo)):
            cv2.imwrite(os.path.join(pasta, f"{int(time.time() * 1000)}.png"), r)
            feitas += 1
            ultimo = r
        time.sleep(intervalo)
    return feitas


def treinar():
    """Treina com todas as pastas em dados/rostos. Devolve a lista de nomes."""
    if not os.path.isdir(PASTA):
        return []
    imagens, ids, nomes = [], [], []
    for nome in sorted(os.listdir(PASTA)):
        p = os.path.join(PASTA, nome)
        if not os.path.isdir(p):
            continue
        nomes.append(nome)
        for arq in os.listdir(p):
            img = cv2.imread(os.path.join(p, arq), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                imagens.append(cv2.resize(img, (200, 200)))
                ids.append(len(nomes) - 1)
    if not imagens:
        return []
    rec = _novo()
    rec.train(imagens, np.array(ids))
    rec.write(MODELO)
    with open(NOMES, "w", encoding="utf-8") as f:
        json.dump(nomes, f)
    return nomes


def reconhecer(camera, segundos=2.0):
    """Olha por alguns segundos e devolve o nome mais votado (ou None)."""
    if not os.path.exists(MODELO):
        return None
    rec = _novo()
    rec.read(MODELO)
    with open(NOMES, encoding="utf-8") as f:
        nomes = json.load(f)
    votos, fim = {}, time.time() + segundos
    while time.time() < fim:
        r = camera.rosto_recortado()
        if r is not None:
            i, dist = rec.predict(r)
            if dist < LIMITE and 0 <= i < len(nomes):
                votos[nomes[i]] = votos.get(nomes[i], 0) + 1
        time.sleep(0.1)
    return max(votos, key=votos.get) if votos else None


class Reconhecedor:
    """Para checar rostos o tempo todo (sem esperar): rec.nome(rosto) -> nome ou None.
    Recarrega sozinho quando alguem aprende um rosto novo."""

    def __init__(self):
        self._rec, self._nomes, self._quando = None, [], None

    def _carregar(self):
        if not os.path.exists(MODELO) or not os.path.exists(NOMES):
            self._rec = None
            return
        quando = os.path.getmtime(MODELO)
        if quando == self._quando:
            return
        rec = _novo()
        rec.read(MODELO)
        with open(NOMES, encoding="utf-8") as f:
            self._nomes = json.load(f)
        self._rec, self._quando = rec, quando

    def nome(self, rosto):
        if rosto is None:
            return None
        self._carregar()
        if self._rec is None:
            return None
        i, dist = self._rec.predict(rosto)
        return self._nomes[i] if dist < LIMITE and 0 <= i < len(self._nomes) else None
