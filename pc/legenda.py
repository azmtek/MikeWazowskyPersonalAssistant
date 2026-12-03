"""Janela com legenda grande para o publico: o que a pessoa falou, o que o Mike respondeu e dicas.

Liga com LEGENDA_GRANDE = True no config.py (ou python mike.py --legenda).
Arraste a janela para o monitor/projetor; ela abre em tela cheia. Usa a fonte do Windows (com acentos).
"""
import os
import textwrap
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

JANELA = "Mike - legenda"
L, A = 1280, 720
VERDE = (120, 200, 60)
FUNDO = (18, 24, 18)
DICAS = [
    "pedra, papel e tesoura",
    "se apresenta",
    "tira uma foto",
    "duelo de olhar",
    "adivinha o número",
    "Mike mandou",
    "conta uma piada",
    "quantas pessoas tem aqui?",
    "copia meus dedos",
    "me imita",
    "o que é um buraco negro?",
    "onde está a estação espacial?",
    "como se diz obrigado em inglês?",
    "qualquer pergunta!",
]
ESTADOS = {"ouvindo": ("Ouvindo...", (90, 220, 90)), "pensando": ("Pensando...", (240, 200, 60)),
           "falando": ("Falando", (90, 160, 255))}
_fontes = {}
_tela_cheia = False


def _fonte(tam, negrito=False):
    chave = (tam, negrito)
    if chave not in _fontes:
        nomes = ["segoeuib.ttf", "arialbd.ttf"] if negrito else ["segoeui.ttf", "arial.ttf"]
        for n in nomes:
            try:
                _fontes[chave] = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", n), tam)
                break
            except OSError:
                continue
        else:
            _fontes[chave] = ImageFont.load_default()
    return _fontes[chave]


def _texto(d, xy, txt, tam, cor, largura_chars, max_linhas, negrito=False):
    x, y = xy
    linhas = textwrap.wrap(txt, largura_chars)[:max_linhas]
    for ln in linhas:
        d.text((x, y), ln, font=_fonte(tam, negrito), fill=cor)
        y += int(tam * 1.25)
    return y


def desenhar(camera):
    img = Image.new("RGB", (L, A), FUNDO)
    d = ImageDraw.Draw(img)
    d.text((40, 24), "MIKE", font=_fonte(64, True), fill=VERDE)
    estado = getattr(getattr(camera, "voz", None), "estado", "")
    if estado in ESTADOS:
        txt, cor = ESTADOS[estado]
        d.ellipse((L - 330, 44, L - 300, 74), fill=cor)
        d.text((L - 285, 34), txt, font=_fonte(40, True), fill=cor)
    y = 130
    if camera.ouviu:
        d.text((40, y), "Você disse:", font=_fonte(30), fill=(170, 170, 170))
        y = _texto(d, (40, y + 40), camera.ouviu, 48, (255, 255, 255), 45, 2) + 20
    if camera.falou:
        d.text((40, y), "Mike:", font=_fonte(30), fill=(170, 170, 170))
        _texto(d, (40, y + 40), camera.falou, 54, VERDE, 40, 5, negrito=True)
    # dicas embaixo, trocando a cada 4 s
    d.rectangle((0, A - 110, L, A), fill=(30, 45, 30))
    i = int(time.time() / 4) % len(DICAS)
    d.text((40, A - 90), f'Fale "Mike, {DICAS[i]}"', font=_fonte(52, True), fill=(255, 255, 255))
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def tela_cheia_uma_vez():
    global _tela_cheia
    if not _tela_cheia:
        cv2.setWindowProperty(JANELA, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        _tela_cheia = True
