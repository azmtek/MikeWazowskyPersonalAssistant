"""Jogo da velha contra o Mike (janela tkinter). Voce e o X, o Mike e o O.

Clique na casa ou use o teclado numerico (7 8 9 / 4 5 6 / 1 2 3). R recomeca, Esc fecha.
O Mike joga com minimax, mas as vezes erra de proposito para dar chance.
"""
import random

LINHAS = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
TECLAS = {"7": 0, "8": 1, "9": 2, "4": 3, "5": 4, "6": 5, "1": 6, "2": 7, "3": 8}


def vencedor(t):
    for a, b, c in LINHAS:
        if t[a] and t[a] == t[b] == t[c]:
            return t[a]
    return "empate" if all(t) else None


def _minimax(t, vez):
    v = vencedor(t)
    if v == "O":
        return 1
    if v == "X":
        return -1
    if v == "empate":
        return 0
    notas = []
    for i in range(9):
        if not t[i]:
            t[i] = vez
            notas.append(_minimax(t, "X" if vez == "O" else "O"))
            t[i] = ""
    return max(notas) if vez == "O" else min(notas)


def melhor_jogada(t, chance_de_errar=0.0):
    livres = [i for i in range(9) if not t[i]]
    if not livres:
        return None
    if random.random() < chance_de_errar:
        return random.choice(livres)
    melhor, nota = livres[0], -2
    for i in livres:
        t[i] = "O"
        n = _minimax(t, "X")
        t[i] = ""
        if n > nota:
            melhor, nota = i, n
    return melhor


def jogar(m=None, chance_de_errar=0.15):
    import tkinter as tk

    falar = (lambda s: m.voz.falar(s, levantar_mic=False)) if m else print
    janela = tk.Tk()
    janela.title("Jogo da velha com o Mike")
    janela.configure(bg="#1f6f3a")
    tab = [""] * 9
    botoes = []
    aviso = tk.Label(janela, text="Sua vez (X)", font=("Arial", 16, "bold"), bg="#1f6f3a", fg="white")
    aviso.grid(row=0, column=0, columnspan=3, pady=8)

    def fim(v):
        if v == "X":
            aviso.config(text="Você ganhou!")
            janela.update()
            falar(random.choice(["Não acredito! Você ganhou. Revanche!", "Ganhou... dessa vez."]))
        elif v == "O":
            aviso.config(text="Mike ganhou!")
            janela.update()
            falar(random.choice(["Ganhei! Um olho só e já enxergo todas as jogadas.", "Vitória do Mike!"]))
        else:
            aviso.config(text="Empate!")
            janela.update()
            falar("Empate. Somos dois gênios.")
        aviso.config(text=aviso.cget("text") + "  (R = de novo, Esc = sair)")

    def desenhar():
        for i, b in enumerate(botoes):
            b.config(text=tab[i], fg="#ffffff" if tab[i] == "X" else "#9df59d")

    def clicar(i):
        if tab[i] or vencedor(tab):
            return
        tab[i] = "X"
        desenhar()
        v = vencedor(tab)
        if v:
            return fim(v)
        aviso.config(text="Mike pensando...")
        janela.update()
        janela.after(400, vez_do_mike)

    def vez_do_mike():
        j = melhor_jogada(tab, chance_de_errar)
        if j is not None:
            tab[j] = "O"
        desenhar()
        v = vencedor(tab)
        if v:
            fim(v)
        else:
            aviso.config(text="Sua vez (X)")

    def recomecar(_=None):
        for i in range(9):
            tab[i] = ""
        desenhar()
        aviso.config(text="Sua vez (X)")

    for i in range(9):
        b = tk.Button(janela, text="", width=4, height=2, font=("Arial", 32, "bold"),
                      bg="#2e9150", activebackground="#3cb565", command=lambda i=i: clicar(i))
        b.grid(row=1 + i // 3, column=i % 3, padx=3, pady=3)
        botoes.append(b)

    def tecla(e):
        if e.char in TECLAS:
            clicar(TECLAS[e.char])
        elif e.char.lower() == "r":
            recomecar()
        elif e.keysym == "Escape":
            janela.destroy()

    janela.bind("<Key>", tecla)
    janela.attributes("-topmost", True)
    janela.focus_force()
    janela.mainloop()


if __name__ == "__main__":
    jogar()
