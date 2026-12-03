"""Calibrar o olho do Mike (e testar qualquer servo).

    python calibrar.py --porta COM104
    python calibrar.py --sem-pico     (so para ver como funciona)

Digite o comando e aperte ENTER:
    1 / 2 / 3     escolhe o servo: 1 = OX (lados), 2 = OY (cima/baixo), 3 = PAL (palpebra)
    75            (um numero) leva o servo direto para 75 graus
    d / a         +2 / -2 graus      (pode repetir: "ddd" = +6)
    c / z         +10 / -10 graus
    n             marca o MINIMO   (na palpebra: FECHADA)
    m             marca o MAXIMO   (na palpebra: ABERTA)
    h             marca o CENTRO   (olho olhando reto para frente)
    i             inverte o sentido (use se o olho fugir de voce ao seguir o rosto)
    t             testa: vai e volta entre os limites (ou pisca, na palpebra)
    g             grava em calibracao.json
    q             sai (pergunta se quer gravar)

Dica: va devagar ate o olho quase ENCOSTAR no limite e volte 3 a 5 graus antes de marcar.
O servo forcando no batente esquenta e estraga.
"""
import argparse
import sys
import time

import config
from pico import Pico

SERVOS = ["OX", "OY", "PAL"]


def mostrar(atual, angulos):
    o = config.OLHO
    print(f"[{atual}] angulo={angulos[atual]:.0f}  |  "
          f"OX min/centro/max={o['OX']['min']}/{o['OX']['centro']}/{o['OX']['max']} inv={o['OX']['inverter']}   "
          f"OY={o['OY']['min']}/{o['OY']['centro']}/{o['OY']['max']} inv={o['OY']['inverter']}   "
          f"PAL aberta/fechada={o['PAL']['aberta']}/{o['PAL']['fechada']}")


def testar(pico, atual, angulos):
    c = config.OLHO[atual]
    if atual == "PAL":
        for _ in range(3):
            pico.mover(PAL=c["fechada"]); time.sleep(0.2)
            pico.mover(PAL=c["aberta"]); time.sleep(0.6)
    else:
        for alvo in (c["min"], c["max"], c["centro"]):
            pico.mover(**{atual: alvo}); time.sleep(0.8)
    pico.mover(**{atual: angulos[atual]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta")
    ap.add_argument("--sem-pico", action="store_true")
    a = ap.parse_args()

    try:
        pico = Pico(a.porta, falso=a.sem_pico)
    except RuntimeError as e:
        sys.exit(f"ERRO: {e}")
    angulos = {"OX": config.OLHO["OX"]["centro"], "OY": config.OLHO["OY"]["centro"],
               "PAL": config.OLHO["PAL"]["aberta"]}
    atual = "OX"
    print(__doc__)
    pico.mover(**angulos)
    mostrar(atual, angulos)
    passos = {"a": -2, "d": 2, "z": -10, "c": 10}
    while True:
        try:
            cmd = input(f"{atual}> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            cmd = "q"
        c = config.OLHO[atual]
        if cmd in ("1", "2", "3"):
            atual = SERVOS[int(cmd) - 1]
            pico.mover(**{atual: angulos[atual]})
        elif cmd.isdigit():
            angulos[atual] = max(0, min(180, int(cmd)))
            pico.mover(**{atual: angulos[atual]})
        elif cmd and all(ch in passos for ch in cmd):
            angulos[atual] = max(0, min(180, angulos[atual] + sum(passos[ch] for ch in cmd)))
            pico.mover(**{atual: angulos[atual]})
        elif cmd == "n":
            c["fechada" if atual == "PAL" else "min"] = angulos[atual]
        elif cmd == "m":
            c["aberta" if atual == "PAL" else "max"] = angulos[atual]
        elif cmd == "h" and atual != "PAL":
            c["centro"] = angulos[atual]
        elif cmd == "i" and atual != "PAL":
            c["inverter"] = not c["inverter"]
        elif cmd == "t":
            testar(pico, atual, angulos)
        elif cmd == "g":
            config.salvar_calibracao()
            print("Gravado em", config.ARQ_CALIBRACAO)
        elif cmd == "q":
            if input("Gravar antes de sair? (s/n) ").strip().lower().startswith("s"):
                config.salvar_calibracao()
                print("Gravado em", config.ARQ_CALIBRACAO)
            break
        elif cmd:
            print("Comando desconhecido. Use 1/2/3, um numero, a/d/z/c, n/m/h/i/t/g/q.")
        mostrar(atual, angulos)
    pico.fechar()
    print()


if __name__ == "__main__":
    main()
