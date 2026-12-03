"""Grava o firmware (firmware/main.py) numa Pico e diz qual placa ela e. Substitui o Thonny.

    python configurar_pico.py A        Pico 1: olho, microfone, ombro e cotovelo
    python configurar_pico.py B        Pico 2: os 4 dedos
    python configurar_pico.py UNICA    uma Pico so com os 11 servos
    python configurar_pico.py A --porta COM14

Ligue SO a Pico que vai configurar (ou use --porta). Feche o Mike, o calibrador e o Thonny antes.
"""
import argparse
import os
import subprocess
import sys

from pico import achar_portas

PASTA = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.join(PASTA, "..", "firmware", "main.py")


def mpremote(porta, *args):
    cmd = [sys.executable, "-m", "mpremote", "connect", porta, *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"ERRO no mpremote: {(r.stderr or r.stdout).strip()}\n"
                 "Feche outros programas usando a Pico e tente de novo.")
    return r.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("placa", choices=["A", "B", "UNICA", "a", "b", "unica"])
    ap.add_argument("--porta")
    a = ap.parse_args()
    placa = a.placa.upper()

    portas = [a.porta] if a.porta else achar_portas()
    if not portas:
        sys.exit("Nenhuma Pico encontrada. Confira o cabo USB (tem cabo que so carrega e nao passa dados).")
    if len(portas) > 1:
        sys.exit(f"Achei {len(portas)} Picos ({', '.join(portas)}). Deixe so uma ligada ou use --porta COMx.")
    porta = portas[0]

    print(f"Gravando o firmware na Pico em {porta} como placa {placa} ...")
    mpremote(porta, "fs", "cp", FIRMWARE, ":main.py")
    if placa == "UNICA":
        mpremote(porta, "exec", "import os\ntry:\n    os.remove('placa.txt')\nexcept OSError:\n    pass")
    else:
        mpremote(porta, "exec", f"f = open('placa.txt', 'w'); f.write('{placa}'); f.close()")
    mpremote(porta, "reset")
    print("Pronto! A Pico reiniciou com o firmware novo.")


if __name__ == "__main__":
    main()
