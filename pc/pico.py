"""Conversa com o(s) Pico(s) pela USB. Seguro para usar de varias threads ao mesmo tempo.

    pico = Pico()                 # acha sozinho TODAS as Picos ligadas (ou Pico("COM5") / Pico("COM5,COM7"))
    pico.mover(OX=90, PAL=40)     # cada servo vai para a Pico que tem ele
    pico.cor("verde")             # so faz algo se a Pico tiver anel de LED
    pico.home()

Com duas Picos (veja firmware/main.py e configurar_pico.py), cada uma conta quais servos tem
(comando QUEM) e o PC manda cada servo para a Pico certa. Com uma Pico so, tudo vai para ela.

Sem Pico ligado: Pico(falso=True) so imprime os comandos (bom para testar no PC).
"""
import threading
import time

CORES = {
    "verde": (0, 255, 0), "vermelho": (255, 0, 0), "azul": (0, 0, 255),
    "amarelo": (255, 200, 0), "rosa": (255, 105, 180), "branco": (255, 255, 255),
    "laranja": (255, 120, 0), "roxo": (150, 0, 255), "apagado": (0, 0, 0),
}
DEDOS = ("F1", "F2", "F3", "F4")


def achar_portas():
    """Todas as portas que parecem uma Pico."""
    from serial.tools import list_ports
    portas = list(list_ports.comports())
    picos = [p.device for p in portas if p.vid == 0x2E8A]          # Raspberry Pi (Pico)
    if not picos:
        picos = [p.device for p in portas if "pico" in (p.description or "").lower()
                 or "usb serial" in (p.description or "").lower()]
    return sorted(picos, key=lambda d: (len(d), d))


def achar_porta():
    portas = achar_portas()
    return portas[0] if portas else None


def listar_portas():
    from serial.tools import list_ports
    return [f"{p.device} - {p.description}" for p in list_ports.comports()]


def dividir(angulos, servos_por_placa):
    """{servo: angulo} -> [{servo: angulo} para cada placa]. Placa com servos=None recebe tudo."""
    partes = []
    for servos in servos_por_placa:
        partes.append({k: v for k, v in angulos.items() if servos is None or k in servos})
    return partes


EVENTOS = ("BOTAO",)               # o que a Pico avisa sozinha: "BOTAO 1" .. "BOTAO 4" (painel de botoes)


class _Placa:
    """Uma Pico ligada numa porta."""

    def __init__(self, porta, mostrar, ao_evento=None):
        import serial
        self.porta, self.mostrar = porta, mostrar
        self.ao_evento = ao_evento     # chamado com "BOTAO 1", "BOTAO 2"...
        self.servos = None             # None = ainda nao sabe -> manda tudo
        self.nome = "?"
        self.trava = threading.Lock()
        self.ultimo_envio = 0.0
        self.rodando = True
        self.pronto = threading.Event()
        self.respondeu_quem = threading.Event()
        try:
            self.ser = serial.Serial(porta, 115200, timeout=0)
        except serial.SerialException as e:
            if "PermissionError" in str(e) or "negado" in str(e).lower() or "denied" in str(e).lower():
                raise RuntimeError(f"A porta {porta} esta ocupada. Feche o Thonny (ou outro programa usando a Pico) "
                                   "e tente de novo. Se continuar, desconecte e reconecte a USB.")
            raise RuntimeError(f"Nao consegui abrir {porta}: {e}")
        threading.Thread(target=self._ler, daemon=True).start()
        self._reiniciar()
        self.escrever("QUEM")
        if not self.respondeu_quem.wait(1.5):
            print(f"[pico] {porta}: firmware antigo (sem QUEM), mando todos os servos para ela")

    def _reiniciar(self):
        """Reinicia a Pico para ela rodar o main.py, mesmo se o Thonny deixou ela parada."""
        with self.trava:
            self.ser.write(b"\r\x03\x03")   # Ctrl+C: para o que estiver rodando
            time.sleep(0.2)
            self.ser.write(b"\x02")           # Ctrl+B: sai do "raw REPL" em que o Thonny deixa a Pico
            time.sleep(0.2)
            self.ser.write(b"\x04")           # Ctrl+D: reinicia e roda o main.py
        if not self.pronto.wait(4.0):
            print(f"[pico] AVISO: a Pico em {self.porta} nao respondeu 'MIKE PICO PRONTO'. Confira se o main.py "
                  "esta salvo nela (python configurar_pico.py) e desconecte/reconecte a USB.")
        self.ultimo_envio = time.time()

    def escrever(self, linha):
        with self.trava:
            self.ultimo_envio = time.time()
            self.ser.write((linha.strip() + "\n").encode())

    def fechar(self):
        self.rodando = False
        try:
            self.ser.close()
        except Exception:
            pass

    def _ler(self):
        buf = b""
        while self.rodando:
            try:
                dados = self.ser.read(self.ser.in_waiting or 1)
            except Exception:
                break
            if not dados:
                time.sleep(0.02)
                continue
            buf += dados
            while b"\n" in buf:
                linha, buf = buf.split(b"\n", 1)
                txt = linha.decode(errors="ignore").strip()
                if "PRONTO" in txt:
                    self.pronto.set()
                elif txt.startswith("SERVOS"):
                    partes = txt.split()
                    self.nome = partes[1] if len(partes) > 1 else "?"
                    self.servos = set(partes[2].split(",")) if len(partes) > 2 else set()
                    self.respondeu_quem.set()
                elif txt.split(" ")[0] in EVENTOS:
                    if self.ao_evento:
                        self.ao_evento(txt)
                elif txt and txt != "PONG" and self.mostrar:
                    print(f"[pico {self.porta}] ->", txt)


class Pico:
    def __init__(self, porta=None, falso=False, mostrar=False):
        self.falso = falso
        self.mostrar = mostrar or falso
        self._rodando = True
        self.placas = []
        self.porta = None
        self.ao_evento = None          # o Mike troca por uma funcao(evento)
        if not falso:
            portas = [p.strip() for p in porta.split(",")] if porta else achar_portas()
            if not portas:
                raise RuntimeError("Pico nao encontrada. Portas: " + "; ".join(listar_portas() or ["nenhuma"]))
            for p in portas:
                try:
                    self.placas.append(_Placa(p, self.mostrar, self._evento))
                except RuntimeError as e:
                    if porta:            # a pessoa pediu essa porta: erro de verdade
                        raise
                    print("[pico]", e)
            if not self.placas:
                raise RuntimeError("Nao consegui abrir nenhuma Pico. Portas: " + ", ".join(portas))
            self.porta = ",".join(pl.porta for pl in self.placas)
            for pl in self.placas:
                quais = "todos" if pl.servos is None else (" ".join(sorted(pl.servos)) or "nenhum")
                print(f"[pico] conectado em {pl.porta} (placa {pl.nome}: {quais})")
            self._avisar_faltando()
        threading.Thread(target=self._batimento, daemon=True).start()

    def _avisar_faltando(self):
        if any(pl.servos is None for pl in self.placas):
            return
        tem = set().union(*(pl.servos for pl in self.placas))
        falta = [s for s in ("OX", "OY", "PAL", "MIC", "S1", "S2", "S3") + DEDOS if s not in tem]
        if falta:
            print("[pico] AVISO: nenhuma Pico ligada tem", " ".join(falta), "(esses servos nao vao mexer)")

    def _evento(self, nome):
        if self.mostrar:
            print("[pico] ->", nome)
        if self.ao_evento:
            try:
                self.ao_evento(nome)
            except Exception as e:
                print("[pico] erro tratando", nome, e)

    def simular(self, nome):
        """Para testar sem o hardware: finge que a Pico mandou, ex. "BOTAO 2"."""
        self._evento(nome.upper())

    # ---------------------------------------------------------------- envio
    def enviar(self, linha):
        """Comando geral (HOME, OFF, COR ...): vai para todas as Picos."""
        for pl in self.placas:
            pl.escrever(linha)
        if self.mostrar and not (self.falso and linha.startswith("OX=")):   # olho manda 20x/s: nao polui
            print("[pico] <-", linha.strip())

    def mover(self, **angulos):
        if not angulos:
            return
        if self.falso:
            self.enviar(" ".join(f"{k}={v:.0f}" for k, v in angulos.items()))
            return
        for pl, parte in zip(self.placas, dividir(angulos, [pl.servos for pl in self.placas])):
            if parte:
                pl.escrever(" ".join(f"{k}={v:.0f}" for k, v in parte.items()))
        if self.mostrar and "OX" not in angulos:
            print("[pico] <-", " ".join(f"{k}={v:.0f}" for k, v in angulos.items()))

    def home(self):
        self.enviar("HOME")

    def soltar(self):
        self.enviar("OFF")

    def cor(self, nome_ou_rgb):
        r, g, b = CORES.get(nome_ou_rgb, (0, 0, 0)) if isinstance(nome_ou_rgb, str) else nome_ou_rgb
        self.enviar(f"COR {r} {g} {b}")

    def arcoiris(self):
        self.enviar("ARCOIRIS")

    def fechar(self):
        self._rodando = False
        try:
            self.home()
            time.sleep(0.2)
        finally:
            for pl in self.placas:
                pl.fechar()

    # ---------------------------------------------------------------- threads
    def _batimento(self):
        # se uma Pico nao recebe nada por 1 s, manda PING para ela nao achar que o PC caiu
        while self._rodando:
            time.sleep(0.5)
            for pl in self.placas:
                if time.time() - pl.ultimo_envio > 1.0:
                    try:
                        pl.escrever("PING")
                    except Exception:
                        pass
