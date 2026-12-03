# Mike - Raspberry Pi Pico (MicroPython)
#
# O Pico so mexe os servos (sinal direto dos pinos GP, energia pela placa Etapa Shield) (e, se existir, o anel de LED). Toda a inteligencia fica no PC.
# Como instalar: abra este arquivo no Thonny e use  Arquivo > Salvar como > Raspberry Pi Pico > main.py
#
# O PC manda uma linha de texto por vez pela USB, por exemplo:
#     OX=90 OY=85 PAL=40
#     S1=90 S2=20 S3=45 F1=120 F2=100 F3=100 F4=60 MIC=30
# Pode mandar so alguns servos. Angulos em graus (0-180), sempre presos aos limites abaixo.
# Outros comandos:
#     PING            -> responde PONG
#     HOME            -> todos os servos voltam para a posicao de descanso
#     OFF             -> desliga o PWM (servos ficam soltos)
#     LIST            -> mostra a tabela de servos
#     COR r g b       -> pinta o anel de LED (0-255 cada)   [so se LED_PIN existir]
#     ARCOIRIS        -> anima o anel em arco-iris          [so se LED_PIN existir]
# A Pico tambem AVISA o PC (uma linha):
#     BOTAO           -> apertaram o botao de falar (GP14 -> botao -> GND)
#     TOQUE           -> encostaram no sensor de toque TTP223 (saida no GP15)
# Sem nada ligado nesses pinos nao acontece nada (botao tem pull-up, toque tem pull-down).
# Se nada chegar por TIMEOUT_MS, tudo volta devagar para HOME (seguranca).
# Para testar sem o PC: com o Thonny conectado, digite no Shell, ex.:  OX=60  e Enter.

import sys
import time
import select
import _thread
from machine import Pin, PWM

# Placa "Etapa Shield": as pilhas entram nos bornes + e -, cada servo vai num conector triplo
# (marrom = GND, vermelho = +, laranja = sinal) e cada sinal sai num pino da fileira de cima,
# que voce liga com um jumper no GP do Pico escrito abaixo. Ligue tambem um GND da placa no GND do Pico.
# A placa tem 7 conectores; os outros 4 servos usam uma segunda placa ou o barramento extra (veja o esquema).
#
# nome: (GPIO do Pico, min, max, descanso, velocidade em graus por tick de 20 ms)
# Os limites largos daqui sao so a protecao final. Os limites finos ficam no PC (calibracao.json).
#
# DUAS PICOS: o mesmo main.py vai nas duas. O arquivo placa.txt (no Pico) diz qual e qual:
#     A     -> Pico 1: olho, microfone, ombro e cotovelo (GP2 a GP8)
#     B     -> Pico 2: os 4 dedos (GP2 a GP5)
#     sem placa.txt -> UNICA: todos os 11 servos numa Pico so (tabela abaixo)
# Para gravar: python configurar_pico.py A   (ou B), com so aquela Pico ligada na USB.
PLACA = "UNICA"
try:
    with open("placa.txt") as _f:
        PLACA = _f.read().strip().upper() or "UNICA"
except OSError:
    pass

SERVOS = {
    # ---- Etapa Shield 1: conectores 1 a 7 -> GP2 a GP8
    "OX": (2, 0, 180, 90, 8),  # olho para os lados
    "OY": (3, 0, 180, 90, 8),  # olho para cima/baixo
    "PAL": (4, 0, 180, 90, 30),  # palpebra (rapida, para piscar)
    # braco do microfone
    "MIC": (5, 0, 120, 0, 4),  # sobe/desce
    # braco articulado: ombro e cotovelo
    "S1": (6, 10, 170, 90, 4),  # ombro frente/tras (dentro do corpo)
    "S2": (7, 0, 110, 10, 4),  # ombro para o lado (na tampa do ombro)
    "S3": (8, 0, 100, 90, 4),  # cotovelo (90 = antebraco para frente)
    # ---- Etapa Shield 2 (ou barra de pinos): os 4 dedos -> GP9 a GP12
    "F1": (9, 0, 180, 0, 8),  # dedo indicador
    "F2": (10, 0, 180, 0, 8),  # dedo medio
    "F3": (11, 0, 180, 0, 8),  # anelar + minimo
    "F4": (12, 0, 180, 0, 8),  # polegar
}
# Para ligar so o olho agora, pode apagar (ou deixar) as outras linhas: servo sem nada no pino nao faz mal.

if PLACA == "A":
    SERVOS = {k: v for k, v in SERVOS.items() if k in ("OX", "OY", "PAL", "MIC", "S1", "S2", "S3")}
elif PLACA == "B":
    # Pico 2 com a sua propria Etapa Shield: conectores 1 a 4 -> GP2 a GP5
    SERVOS = {
        "F1": (2, 0, 180, 0, 8),  # dedo indicador
        "F2": (3, 0, 180, 0, 8),  # dedo medio
        "F3": (4, 0, 180, 0, 8),  # anelar + minimo
        "F4": (5, 0, 180, 0, 8),  # polegar
    }

LED_PIN = 16          # anel de LED (NeoPixel/WS2812), fio DIN. Sem anel ligado nao faz mal. None = desliga
NUM_LEDS = 12         # quantos LEDs o seu anel tem (8, 12, 16, 24...)
BOTAO_PIN = 14        # botao de falar: um lado no GP14, o outro no GND. None = desliga
TOQUE_PIN = 15        # sensor de toque TTP223: SIG no GP15, VCC no 3V3, GND no GND. None = desliga

MIN_US, MAX_US = 500, 2400       # pulso do SG90 (0 .. 180 graus)
TICK_MS = 5           # nucleo 0: USB, LEDs e sensores
SERVO_MS = 10         # nucleo 1: servos (100 vezes por segundo, com freada suave no fim)
TIMEOUT_MS = 3000

_pwm = {}
_pos = {}
_target = {}
_enabled = True
_soltos = False
_core1_vivo = True
_leds = None
_rainbow = -1
_botao = None
_toque = None
_botao_antes = 1
_toque_antes = 0
_aviso_ms = 0


def _write(name, deg):
    us = MIN_US + (MAX_US - MIN_US) * deg / 180.0
    _pwm[name].duty_u16(int(us * 65535 / 20000))


def clamp(name, deg):
    _, lo, hi, _, _ = SERVOS[name]
    return max(lo, min(hi, deg))


def setup():
    global _leds, _botao, _toque
    for name, (gpio, lo, hi, home, spd) in SERVOS.items():
        p = PWM(Pin(gpio))
        p.freq(50)
        _pwm[name] = p
        _pos[name] = float(home)
        _target[name] = float(home)
        _write(name, home)
    if LED_PIN is not None:
        import neopixel
        _leds = neopixel.NeoPixel(Pin(LED_PIN), NUM_LEDS)
        fill(0, 0, 0)
    if BOTAO_PIN is not None:
        _botao = Pin(BOTAO_PIN, Pin.IN, Pin.PULL_UP)
    if TOQUE_PIN is not None:
        _toque = Pin(TOQUE_PIN, Pin.IN, Pin.PULL_DOWN)


def sensores():
    """Avisa o PC quando apertam o botao ou encostam no sensor (so na borda, com 400 ms de folga)."""
    global _botao_antes, _toque_antes, _aviso_ms
    agora = time.ticks_ms()
    if _botao is not None:
        v = _botao.value()
        if v == 0 and _botao_antes == 1 and time.ticks_diff(agora, _aviso_ms) > 400:
            print("BOTAO")
            _aviso_ms = agora
        _botao_antes = v
    if _toque is not None:
        v = _toque.value()
        if v == 1 and _toque_antes == 0 and time.ticks_diff(agora, _aviso_ms) > 400:
            print("TOQUE")
            _aviso_ms = agora
        _toque_antes = v


def fill(r, g, b):
    if _leds is None:
        return
    for i in range(NUM_LEDS):
        _leds[i] = (r, g, b)
    _leds.write()


def _wheel(pos):
    pos = pos & 255
    if pos < 85:
        return (255 - pos * 3, pos * 3, 0)
    if pos < 170:
        pos -= 85
        return (0, 255 - pos * 3, pos * 3)
    pos -= 170
    return (pos * 3, 0, 255 - pos * 3)


_rainbow_ms = 0


def rainbow_step():
    global _rainbow, _rainbow_ms
    if _leds is None or _rainbow < 0:
        return
    agora = time.ticks_ms()
    if time.ticks_diff(agora, _rainbow_ms) < 20:
        return
    _rainbow_ms = agora
    for i in range(NUM_LEDS):
        _leds[i] = _wheel(i * 256 // NUM_LEDS + _rainbow)
    _leds.write()
    _rainbow += 4
    if _rainbow > 255 * 3:
        _rainbow = -1


def home():
    for name, v in SERVOS.items():
        _target[name] = float(v[3])


def parse_line(line):
    """Devolve um dict {nome: angulo}, uma string de comando, uma tupla ("COR", r, g, b) ou None."""
    line = line.strip()
    if not line:
        return None
    up = line.upper()
    if up in ("PING", "HOME", "OFF", "LIST", "ARCOIRIS", "QUEM"):
        return up
    if up.startswith("COR"):
        try:
            r, g, b = [max(0, min(255, int(x))) for x in up.split()[1:4]]
            return ("COR", r, g, b)
        except (ValueError, IndexError):
            return None
    out = {}
    for tok in line.replace(",", " ").split():
        if "=" not in tok:
            continue
        k, v = tok.split("=", 1)
        k = k.strip().upper()
        if k in SERVOS:
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


def _servos_core1():
    """Roda no SEGUNDO nucleo da Pico: so cuida dos servos, sem esperar a USB nem os LEDs.
    Movimento suave: anda rapido longe do alvo e freia perto dele."""
    global _soltos
    nomes = list(SERVOS)
    vel = {n: SERVOS[n][4] * SERVO_MS / 20.0 for n in nomes}   # velocidade estava em graus por 20 ms
    while _core1_vivo:
        if not _enabled:
            if not _soltos:
                for p in _pwm.values():
                    p.duty_u16(0)
                _soltos = True
            time.sleep_ms(SERVO_MS)
            continue
        _soltos = False
        for n in nomes:
            cur, tgt = _pos[n], _target[n]
            d = tgt - cur
            if d == 0:
                continue
            if -0.5 < d < 0.5:
                novo = tgt
            else:
                passo = d * 0.35                      # freada suave
                v = vel[n]
                if passo > v:
                    passo = v
                elif passo < -v:
                    passo = -v
                elif -0.5 < passo < 0.5:
                    passo = 0.5 if d > 0 else -0.5
                novo = cur + passo
            _pos[n] = novo
            _write(n, novo)
        time.sleep_ms(SERVO_MS)


def main():
    global _enabled, _rainbow
    setup()
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    buf = ""
    last_rx = time.ticks_ms()
    _thread.start_new_thread(_servos_core1, ())
    print("MIKE PICO PRONTO")
    while True:
        while poll.poll(0):
            ch = sys.stdin.read(1)
            if ch in ("\n", "\r"):
                cmd = parse_line(buf)
                buf = ""
                if cmd is None:
                    continue
                last_rx = time.ticks_ms()
                if cmd == "PING":
                    print("PONG")
                elif cmd == "HOME":
                    _enabled = True
                    home()
                elif cmd == "OFF":
                    _enabled = False                  # o nucleo 1 solta os servos
                elif cmd == "QUEM":
                    print("SERVOS", PLACA, ",".join(SERVOS))
                elif cmd == "LIST":
                    for n, v in SERVOS.items():
                        print(n, v, round(_pos[n], 1))
                elif cmd == "ARCOIRIS":
                    _rainbow = 0
                elif isinstance(cmd, tuple):
                    _rainbow = -1
                    fill(cmd[1], cmd[2], cmd[3])
                else:
                    _enabled = True
                    for k, v in cmd.items():
                        _target[k] = clamp(k, v)
            elif len(buf) < 200:
                buf += ch
        if time.ticks_diff(time.ticks_ms(), last_rx) > TIMEOUT_MS:
            home()
        rainbow_step()
        sensores()
        time.sleep_ms(TICK_MS)


try:
    main()
finally:
    _core1_vivo = False                           # Ctrl+C / reinicio: para o nucleo 1 tambem
    time.sleep_ms(30)
