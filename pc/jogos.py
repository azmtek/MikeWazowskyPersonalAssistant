"""Jogos para os visitantes brincarem sozinhos com o Mike.

    duelo de olhar   -> quem piscar primeiro perde (camera le os seus olhos)
    adivinha o numero-> o Mike pensa num numero de 1 a 50 e diz "mais alto" / "mais baixo"
    Mike mandou      -> faca so o que o Mike MANDOU (camera le o seu corpo)

As funcoes "puras" (sem camera) ficam em cima, para dar para testar com pytest.
"""
import json
import os
import random
import re
import threading
import time

import config
from comandos import NUMEROS, normalizar

ARQ_RECORDES = os.path.join(config.PASTA_DADOS, "recordes.json")


# ====================================================================== ajudantes (testaveis)
def numero_do_texto(texto):
    """'vinte e cinco' -> 25 ; 'acho que 17' -> 17 ; 'sei la' -> None"""
    t = normalizar(texto)
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    total, achou = 0, False
    for p in t.split():
        if p in NUMEROS:
            total += NUMEROS[p]
            achou = True
    return total if achou else None


def ler_recorde(jogo):
    try:
        with open(ARQ_RECORDES, encoding="utf-8") as f:
            return json.load(f).get(jogo)
    except (OSError, ValueError):
        return None


def salvar_recorde(jogo, valor):
    try:
        with open(ARQ_RECORDES, encoding="utf-8") as f:
            dados = json.load(f)
    except (OSError, ValueError):
        dados = {}
    dados[jogo] = valor
    with open(ARQ_RECORDES, "w", encoding="utf-8") as f:
        json.dump(dados, f)


# ---------------------------------------------------------------- poses (Mike mandou)
# pontos do MediaPipe Pose (lado da PESSOA): 0 nariz, 11/12 ombro esq/dir, 15/16 pulso esq/dir
NARIZ, OMBRO_E, OMBRO_D, PULSO_E, PULSO_D = 0, 11, 12, 15, 16


def _levantada(pts, pulso, ombro):
    return pts[pulso][1] < pts[ombro][1] - 0.08         # y cresce para baixo


def _abaixada(pts, pulso, ombro):
    return pts[pulso][1] > pts[ombro][1] + 0.10


def pose_ok(nome, pts):
    """A pessoa esta fazendo a pose `nome`? pts = 33 x [x, y] (0..1)."""
    le = _levantada(pts, PULSO_E, OMBRO_E)
    ld = _levantada(pts, PULSO_D, OMBRO_D)
    largura = abs(pts[OMBRO_E][0] - pts[OMBRO_D][0]) or 0.2
    if nome == "direita":
        return ld and not le
    if nome == "esquerda":
        return le and not ld
    if nome == "duas":
        return le and ld
    if nome == "baixo":
        return _abaixada(pts, PULSO_E, OMBRO_E) and _abaixada(pts, PULSO_D, OMBRO_D)
    if nome == "abrir":                                  # bracos abertos, na altura dos ombros
        return all(abs(pts[p][1] - pts[o][1]) < 0.15 and abs(pts[p][0] - pts[o][0]) > largura * 0.9
                   for p, o in ((PULSO_E, OMBRO_E), (PULSO_D, OMBRO_D)))
    if nome == "cabeca":                                 # maos na cabeca
        return all(pts[p][1] < pts[o][1] and abs(pts[p][0] - pts[NARIZ][0]) < largura * 1.2
                   for p, o in ((PULSO_E, OMBRO_E), (PULSO_D, OMBRO_D)))
    return False


ORDENS = {
    "direita": "levanta a mão direita",
    "esquerda": "levanta a mão esquerda",
    "duas": "levanta as duas mãos",
    "baixo": "abaixa as mãos",
    "abrir": "abre os braços",
    "cabeca": "põe as mãos na cabeça",
}


# ====================================================================== duelo de olhar
def duelo_de_olhar(m, t):
    cam = m.camera
    if not cam:
        m.voz.falar("Estou sem câmera agora.")
        return
    m.voz.falar("Duelo de olhar! Quem piscar primeiro perde. E eu sou muito bom nisso, eu só tenho um olho.")
    if cam.rosto_recortado(1.0) is None:
        m.voz.falar("Fica bem de frente para mim, pertinho da câmera.")
        time.sleep(2)
    if cam._rosto_det is False:
        m.voz.falar("Hoje eu não consigo ver os seus olhos direito. Vamos jogar outra coisa?")
        return
    recorde = ler_recorde("duelo")
    cam.rapido = True
    m.olho.sem_piscar = True
    try:
        m.voz.falar("Olha bem no meu olho. Três, dois, um... valendo!", levantar_mic=False)
        inicio = time.time()
        limite_mike = random.uniform(6, 25) if random.random() < 0.4 else 999   # as vezes o Mike perde
        sem_rosto = None
        provocou = False
        while True:
            agora = time.time()
            dur = agora - inicio
            if not provocou and dur > 5:
                provocou = True
                threading.Thread(target=m.voz.falar, args=(random.choice([
                    "Não pisca, hein!", "Tá ardendo? Tá ardendo?", "Pensa em areia nos olhos...",
                    "Olha o vento!"]), False), daemon=True).start()
            if dur >= limite_mike:
                m.olho.sem_piscar = False
                m.olho.piscar(agora, 2)
                time.sleep(0.4)
                m.pico.arcoiris()
                m.voz.falar(f"Ah não, eu pisquei! Você ganhou, aguentou {dur:.0f} segundos!")
                break
            if cam.rosto_recortado(0.5) is None:
                sem_rosto = sem_rosto or agora
                if agora - sem_rosto > 1.5:
                    m.voz.falar("Ei, você saiu da frente! Isso conta como piscar. Ganhei!")
                    break
            else:
                sem_rosto = None
            if cam.olhos_fechados and agora - cam.expr_t < 0.3 and dur > 0.5:
                m.pico.cor("verde")
                txt = f"Piscou! Ganhei! Você aguentou {dur:.1f} segundos."
                if recorde is None or dur > recorde:
                    salvar_recorde("duelo", round(dur, 1))
                    txt += " Mas é o recorde do dia! Parabéns!"
                elif recorde:
                    txt += f" O recorde é {recorde:.0f} segundos."
                m.voz.falar(txt)
                break
            if dur > 90:
                m.voz.falar("Noventa segundos! Você é um robô também? Empate técnico.")
                break
            time.sleep(0.03)
    finally:
        cam.rapido = False
        m.olho.sem_piscar = False
        m.olho.piscar(time.time())


# ====================================================================== adivinha o numero
def adivinha_numero(m, t, maximo=50, tentativas=7):
    alvo = random.randint(1, maximo)
    m.voz.falar(f"Pensei num número de 1 a {maximo}. Você tem {tentativas} chances. Qual é o seu palpite?")
    for i in range(1, tentativas + 1):
        resp = m.voz.perguntar("Seu palpite?") if i > 1 else m.voz.ouvir()
        if not resp:
            resp = m.voz.perguntar("Fala um número.")
        if not resp or normalizar(resp) in ("para", "parar", "chega", "desisto", "sair"):
            m.voz.falar(f"Tudo bem. O número era {alvo}.")
            return
        n = numero_do_texto(resp)
        if n is None:
            m.voz.falar("Isso não é número! Perdeu essa chance.")
            continue
        if n == alvo:
            m.pico.arcoiris()
            m.olho.piscar(time.time(), 2)
            m.voz.falar(f"Acertou! Era {alvo}! Você levou {i} {'chance' if i == 1 else 'chances'}. "
                        + ("Você leu a minha mente?" if i <= 3 else "Muito bem!"))
            return
        if n < alvo:
            m.olho.olhar(time.time(), 0.5, 0.1, 1.2)
            dica = "Mais alto!"
        else:
            m.olho.olhar(time.time(), 0.5, 0.9, 1.2)
            dica = "Mais baixo!"
        restam = tentativas - i
        if restam:
            m.voz.falar(f"{dica} Faltam {restam}.", levantar_mic=False)
    m.voz.falar(f"Acabaram as chances! O número era {alvo}. Quer tentar de novo? Fala: Mike, adivinha o número.")


# ====================================================================== Mike mandou
def _esperar_pose(cam, nome, segundos=3.0):
    fim, seguidos = time.time() + segundos, 0
    while time.time() < fim:
        pts = cam.pose(0.4)
        if pts is not None and pose_ok(nome, pts):
            seguidos += 1
            if seguidos >= 3:
                return True
        else:
            seguidos = 0
        time.sleep(0.1)
    return False


def mike_mandou(m, t, rodadas=6):
    cam = m.camera
    if not cam:
        m.voz.falar("Estou sem câmera agora.")
        return
    anterior = cam.modo
    cam.modo = "corpo"
    pontos = 0
    try:
        m.voz.falar("Mike mandou! Só faça o que eu falar com Mike mandou na frente. "
                    "Se eu não falar, não vale! Fica um pouco longe para eu ver os seus braços.")
        time.sleep(1.5)
        if cam.pose(1.5) is None:
            m.voz.falar("Não estou te vendo inteiro. Dá uns passos para trás.")
            time.sleep(2.5)
            if cam.pose(1.5) is None:
                m.voz.falar("Ainda não te vejo. Vamos jogar outra hora!")
                return
        ultima = None
        for r in range(rodadas):
            pts = cam.pose(1.0)
            opcoes = [k for k in ORDENS if k != ultima and not (pts is not None and pose_ok(k, pts))]
            nome = random.choice(opcoes or list(ORDENS))
            ultima = nome
            mandou = random.random() < 0.7 or r == 0
            m.voz.falar(("Mike mandou: " if mandou else "") + ORDENS[nome] + "!", levantar_mic=False)
            fez = _esperar_pose(cam, nome)
            if mandou and fez:
                pontos += 1
                m.pico.cor("verde")
                m.voz.falar(random.choice(["Isso!", "Boa!", "Muito bem!"]), levantar_mic=False)
            elif mandou:
                m.pico.cor("vermelho")
                m.voz.falar("Eu mandei e você não fez!", levantar_mic=False)
            elif fez:
                m.pico.cor("vermelho")
                m.olho.piscar(time.time(), 2)
                m.voz.falar("Peguei! Eu não falei Mike mandou!", levantar_mic=False)
            else:
                pontos += 1
                m.pico.cor("verde")
                m.voz.falar("Boa, não caiu na pegadinha!", levantar_mic=False)
        recorde = ler_recorde("mike_mandou") or 0
        txt = f"Fim de jogo! Você fez {pontos} de {rodadas} pontos."
        if pontos == rodadas:
            txt += " Perfeito! Você é bom demais."
            m.pico.arcoiris()
        if pontos > recorde:
            salvar_recorde("mike_mandou", pontos)
        m.voz.falar(txt)
    finally:
        cam.modo = anterior if anterior != "corpo" else "olhos"
