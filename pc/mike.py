"""MIKE - programa principal. Roda no PC; o Pico so mexe os motores.

    python mike.py                     tudo ligado (Pico, camera, microfone)
    python mike.py --teclado           voce DIGITA em vez de falar (bom para testar)
    python mike.py --sem-pico          sem o Pico ligado (mostra os comandos no terminal)
    python mike.py --sem-camera        sem camera
    python mike.py --imitar            ja comeca imitando o seu braco
    python mike.py --braco esquerdo    o Mike copia o seu braco esquerdo (padrao: direito)
    python mike.py --porta COM5        se ele nao achar o Pico sozinho (duas Picos: --porta COM5,COM7)
    python mike.py --sem-reacoes       sem acenar/sorrir/cochilar sozinho
    python mike.py --legenda           janela com legenda grande (para o publico / projetor)

Fale "Mike" e o comando, ex.: "Mike, que horas sao?". So "Mike" -> ele responde "Oi?" e espera.
Painel de botoes na Pico (config.BOTOES): o botao de falar dispensa o "Mike"; os outros sao atalhos.
Digitando (--teclado), /botao 1 ... /botao 4 fingem os botoes.
Na janela da camera, q fecha tudo. No terminal, Ctrl+C.
"""
import argparse
import random
import sys
import threading
import time
import traceback

import config
from comandos import calcular, escolher, tirar_ativacao
from habilidades import COMANDOS, conta, conversar
from ia import IA
from olhos import Olho
from pico import Pico


class Mike:
    def __init__(self, args):
        self.rodando = True
        self.dormindo = False
        self.pico = Pico(args.porta, falso=args.sem_pico, mostrar=args.debug)
        self.olho = Olho(config.OLHO, config.PISCAR_A_CADA)
        self.camera = None
        if not args.sem_camera:
            from camera import Camera
            self.camera = Camera(self.pico, self.olho, mostrar=not args.sem_janela,
                                 braco="left" if args.braco == "esquerdo" else "right")
            if args.imitar:
                self.camera.modo = "imitar"
            self.camera.start()
        else:
            self._olho_sem_camera()
        from voz import Voz
        self.voz = Voz(self.pico, teclado=args.teclado, ao_mudar_legenda=self._legenda)
        if self.camera:
            self.camera.voz = self.voz
        self._preparar_falas()
        self.ia = IA()
        self.ia.aquecer()
        self.teclado = args.teclado
        self.ultima_interacao = time.time()   # ultimo comando de alguem (para ele se animar sozinho)
        self.conversa_ate = 0.0               # ate quando ouve SEM precisar falar "Mike" de novo
        self.acao = threading.Lock()          # so uma acao por vez (comando ou reacao sozinha)
        self.botao_ate = 0.0                  # apertaram o botao: ouve sem "Mike" ate esse horario
        import queue
        self.pedidos = queue.Queue()          # atalhos do painel de botoes, feitos pelo laco principal
        self.pico.ao_evento = self._evento_pico
        self.comportamento = None
        if self.camera and not args.sem_reacoes:
            from comportamento import Comportamento
            self.comportamento = Comportamento(self)
            self.comportamento.start()

    def _preparar_falas(self):
        """Deixa pronto o audio das frases que ele mais fala (sai na hora, sem esperar a internet)."""
        import comportamento as c
        fixas = (c.FRASES_SORRISO + c.FRASES_ACORDAR + c.FRASES_SUSTO + c.FRASES_PISCADA + c.CONVITES
                 + c.PUXAR_ASSUNTO
                 + ["Oi?", "Fala!", "Pode falar.", "Mike ligado! Fala Mike e o que você quer.",
                    "Oi! Mike na área. É só chamar.", "Não ouvi.", "Isso!", "Boa!", "Muito bem!"])
        self.voz.preparar(fixas)

    # ---------------------------------------------------------------- painel de botoes
    def _evento_pico(self, nome):
        print(f"[mike] {nome.lower()}")
        self.ultima_interacao = time.time()
        partes = nome.split()
        n = int(partes[1]) if len(partes) > 1 and partes[1].isdigit() else 1
        acao = config.BOTOES.get(n, "falar")
        if acao != "falar":
            if self.acao.locked() or not self.pedidos.empty():   # ja fazendo outra coisa: ignora
                return
            if self.comportamento:
                self.comportamento.acordar()
            self.dormindo = self.olho.dormindo = False
            self.olho.piscar(time.time())
            threading.Thread(target=_bip, daemon=True).start()
            self.pedidos.put(acao)                   # o laco principal faz (ele e o unico que usa o microfone)
            return
        self.botao_ate = time.time() + config.BOTAO_OUVE_SEGUNDOS
        if self.dormindo:
            self.dormindo = False
            self.olho.dormindo = False
        if self.comportamento:
            self.comportamento.acordar()
        self.olho.piscar(time.time())
        self.pico.cor("azul")
        if self.camera:
            self.camera.ouviu, self.camera.falou = "", ""
        threading.Thread(target=_bip, daemon=True).start()

    def _tem_alguem(self):
        return self.camera is None or self.camera.rosto_recortado(2.0) is not None

    def _legenda(self, texto):
        if self.camera:
            self.camera.legenda = texto
            if texto.startswith("voce: "):
                self.camera.ouviu, self.camera.falou = texto[6:], ""
            elif texto.startswith("mike: "):
                self.camera.falou = texto[6:]

    def _olho_sem_camera(self):
        # sem camera o olho continua vivo: passeia e pisca
        import threading

        def laco():
            while self.rodando:
                self.pico.mover(**self.olho.atualizar(time.time(), None))
                time.sleep(0.05)
        threading.Thread(target=laco, daemon=True).start()

    # ---------------------------------------------------------------- um comando
    def executar(self, texto):
        cmd = escolher(texto, COMANDOS)
        if cmd is None and calcular(texto) is not None:
            funcao, nome = conta, "conta"
        elif cmd is None:
            funcao, nome = conversar, "IA"
        else:
            funcao, nome = cmd.funcao, cmd.nome
        print(f"[comando] {nome}")
        self.ultima_interacao = time.time()
        with self.acao:
            if self.comportamento:
                self.comportamento.acordar()
            try:
                funcao(self, texto)
            except Exception:
                traceback.print_exc()
                self.pico.cor("vermelho")
                self.voz.falar("Ih, deu um erro aqui dentro. Olha o terminal.")
        self.ultima_interacao = time.time()
        if config.CONVERSA_CONTINUA_SEGUNDOS and nome not in ("tchau", "dormir", "dorme"):
            self.conversa_ate = time.time() + config.CONVERSA_CONTINUA_SEGUNDOS

    # ---------------------------------------------------------------- laco principal
    def rodar(self):
        self.pico.home()
        self.voz.falar(random.choice([
            "Mike ligado! Fala Mike e o que você quer.",
            "Oi! Mike na área. É só chamar.",
        ]))
        while self.rodando:
            if self.camera and self.camera.pediu_sair:
                break
            if not self.pedidos.empty():
                self.executar(self.pedidos.get())
                continue
            # espera fala em pedacos curtos, para um botao apertado nao esperar muito
            frase = self.voz.ouvir(segundos=2)
            if not self.pedidos.empty():
                continue
            if not frase:
                continue
            if self.teclado and frase.strip().lower().startswith("/botao"):
                self.pico.simular(frase.strip()[1:].replace("botao", "BOTAO"))
                continue
            ativou, resto = tirar_ativacao(frase, config.PALAVRAS_DE_ATIVACAO)
            if not ativou and time.time() < self.botao_ate:
                ativou, resto = True, frase          # apertou o botao: nao precisa falar "Mike"
            self.botao_ate = 0.0
            if self.teclado and not ativou:          # digitando, nao precisa escrever "Mike"
                ativou, resto = True, frase
            if not ativou and time.time() < self.conversa_ate and self._tem_alguem():
                ativou, resto = True, frase          # continuando a conversa: nao precisa repetir "Mike"
            if not ativou:
                continue
            if self.dormindo:
                if any(p in resto for p in ("acorda", "acordar", "levanta", "bom dia")):
                    self.dormindo = False
                    self.olho.dormindo = False
                    self.olho.piscar(time.time(), 2)
                    self.voz.falar("Hum? Ah, oi! Eu não estava dormindo, estava descansando o olho.")
                continue
            if not resto:
                self.olho.piscar(time.time())
                self.voz.falar(random.choice(["Oi?", "Fala!", "Pode falar."]), levantar_mic=False)
                resto = self.voz.ouvir()
                if not resto:
                    continue
            self.executar(resto)

    def desligar(self):
        self.rodando = False
        if self.camera:
            self.camera.parar()
        self.pico.fechar()


def _bip():
    try:
        import winsound
        winsound.Beep(880, 120)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="Mike, o assistente")
    ap.add_argument("--porta")
    ap.add_argument("--teclado", action="store_true", help="digitar em vez de falar")
    ap.add_argument("--sem-pico", action="store_true")
    ap.add_argument("--sem-camera", action="store_true")
    ap.add_argument("--sem-janela", action="store_true", help="camera ligada mas sem mostrar a janela")
    ap.add_argument("--imitar", action="store_true")
    ap.add_argument("--braco", choices=["direito", "esquerdo"], default="direito")
    ap.add_argument("--debug", action="store_true", help="mostra tudo o que vai para o Pico")
    ap.add_argument("--legenda", action="store_true", help="janela com legenda grande para o publico")
    ap.add_argument("--sem-reacoes", action="store_true",
                    help="sem acenar/sorriso/cochilo sozinho (so responde quando chamam)")
    args = ap.parse_args()
    if args.legenda:
        config.LEGENDA_GRANDE = True

    try:
        mike = Mike(args)
    except RuntimeError as e:
        sys.exit(f"ERRO: {e}\nDica: rode com --sem-pico para testar sem o Pico.")
    try:
        mike.rodar()
    except KeyboardInterrupt:
        pass
    finally:
        mike.desligar()
        print("Mike desligado.")


if __name__ == "__main__":
    main()
