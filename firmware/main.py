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
#     BASE=passos     -> gira a base (motor de passo 28BYJ-48 + placa ULN2003), em passos a partir do zero
#     BASE0           -> a posicao atual da base vira o zero
# A Pico tambem AVISA o PC (uma linha):
#     BOTAO 1 .. BOTAO 4  -> apertaram um botao do painel (cada botao: um lado no GP, o outro no GND)
# Sem nada ligado nesses pinos nao acontece nada (os botoes tem pull-up).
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
BOTOES = (14, 15, 17, 22)   # painel: botao 1 no GP14, 2 no GP15, 3 no GP17, 4 no GP22 (o outro lado no GND)
STEP_PINS = (18, 19, 20, 21)  # motor de passo da base: IN1..IN4 da ULN2003. None = sem motor
BASE_MAX = 4096               # quantos passos ele pode ir para cada lado (4096 = uma volta no 28BYJ-48)
STEP_MS = 2                   # 1 passo a cada 2 ms (mais rapido que isso o 28BYJ-48 perde passo)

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
_botoes = []
_botoes_antes = []
_aviso_ms = 0
_step = []
_base_pos = 0
_base_alvo = 0


def _write(name, deg):
    us = MIN_US + (MAX_US - MIN_US) * deg / 180.0
    _pwm[name].duty_u16(int(us * 65535 / 20000))


def clamp(name, deg):
    _, lo, hi, _, _ = SERVOS[name]
    return max(lo, min(hi, deg))


def setup():
    global _leds, _botoes_antes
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
    for g in BOTOES or ():
        _botoes.append(Pin(g, Pin.IN, Pin.PULL_UP))
    _botoes_antes = [1] * len(_botoes)
    for g in STEP_PINS or ():
        _step.append(Pin(g, Pin.OUT, value=0))


def sensores():
    """Avisa o PC quando apertam um botao (so quando aperta, com 300 ms de folga contra repique)."""
    global _aviso_ms
    agora = time.ticks_ms()
    for i, b in enumerate(_botoes):
        v = b.value()
        if v == 0 and _botoes_antes[i] == 1 and time.ticks_diff(agora, _aviso_ms) > 300:
            print("BOTAO", i + 1)
            _aviso_ms = agora
        _botoes_antes[i] = v


# meio-passo do 28BYJ-48 (8 fases)
_FASES = ((1, 0, 0, 0), (1, 1, 0, 0), (0, 1, 0, 0), (0, 1, 1, 0),
          (0, 0, 1, 0), (0, 0, 1, 1), (0, 0, 0, 1), (1, 0, 0, 1))


def _passo_base():
    """Um passo em direcao ao alvo. Parado, desliga as bobinas (nao esquenta). Roda no nucleo 1."""
    global _base_pos
    if not _step:
        return
    if _base_pos == _base_alvo:
        for p in _step:
            p.value(0)
        return
    _base_pos += 1 if _base_alvo > _base_pos else -1
    f = _FASES[_base_pos % 8]
    for p, v in zip(_step, f):
        p.value(v)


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
    global _base_alvo
    for name, v in SERVOS.items():
        _target[name] = float(v[3])
    _base_alvo = 0


def parse_line(line):
    """Devolve um dict {nome: angulo}, uma string de comando, uma tupla ("COR", r, g, b) ou None."""
    line = line.strip()
    if not line:
        return None
    up = line.upper()
    if up in ("PING", "HOME", "OFF", "LIST", "ARCOIRIS", "QUEM", "BASE0"):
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
        if k == "BASE" and _step:
            try:
                out["BASE"] = max(-BASE_MAX, min(BASE_MAX, int(float(v))))
            except ValueError:
                pass
        elif k in SERVOS:
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


def _mover_base(passos):
    global _base_alvo
    _base_alvo = passos


def _base_zero():
    global _base_pos, _base_alvo
    _base_alvo = _base_pos = 0


def _servos_core1():
    """Roda no SEGUNDO nucleo da Pico: so cuida dos servos, sem esperar a USB nem os LEDs.
    Movimento suave: anda rapido longe do alvo e freia perto dele."""
    global _soltos
    nomes = list(SERVOS)
    vel = {n: SERVOS[n][4] * SERVO_MS / 20.0 for n in nomes}   # velocidade estava em graus por 20 ms
    proximo_servo = time.ticks_ms()
    proximo_passo = time.ticks_ms()
    while _core1_vivo:
        agora = time.ticks_ms()
        if time.ticks_diff(agora, proximo_passo) >= 0:
            proximo_passo = time.ticks_add(agora, STEP_MS)
            _passo_base()
        if time.ticks_diff(agora, proximo_servo) < 0:
            time.sleep_ms(1)
            continue
        proximo_servo = time.ticks_add(agora, SERVO_MS)
        if not _enabled:
            if not _soltos:
                for p in _pwm.values():
                    p.duty_u16(0)
                _soltos = True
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
                    print("SERVOS", PLACA, ",".join(list(SERVOS) + (["BASE"] if _step else [])))
                elif cmd == "BASE0":
                    _base_zero()
                elif cmd == "LIST":
                    for n, v in SERVOS.items():
                        print(n, v, round(_pos[n], 1))
                    if _step:
                        print("BASE", _base_pos, "->", _base_alvo)
                elif cmd == "ARCOIRIS":
                    _rainbow = 0
                elif isinstance(cmd, tuple):
                    _rainbow = -1
                    fill(cmd[1], cmd[2], cmd[3])
                else:
                    _enabled = True
                    for k, v in cmd.items():
                        if k == "BASE":
                            _mover_base(v)
                        else:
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
