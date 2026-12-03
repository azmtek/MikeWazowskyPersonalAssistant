"""Ouvir e falar.

    voz = Voz(pico)            # microfone de verdade
    voz = Voz(pico, teclado=True)   # para testar sem microfone: voce digita, ele fala
    texto = voz.ouvir()
    voz.falar("Oi!")

Ouvir: Google (precisa de internet) ou Vosk (offline). Se o Google falhar por falta de internet
e o modelo do Vosk existir, troca sozinho.
Falar: gTTS (voz do Google) ou pyttsx3 (voz do Windows, offline). Se o gTTS falhar, usa o pyttsx3.
Enquanto fala, o Mike levanta o braco do microfone.

Para ser rapido: o texto e falado frase por frase. Enquanto uma frase toca, a proxima ja esta sendo
gerada (fila). As frases curtas ficam guardadas em dados/fala_cache e saem na hora da segunda vez em diante.
"""
import hashlib
import json
import os
import queue
import re
import tempfile
import threading
import time

import config


# O modelo pequeno do Vosk nao conhece a palavra "Mike" e escreve "que" ou "mas que" no lugar.
COMO_O_VOSK_ESCREVE_MIKE = ("mas que", "mais que", "ai que", "a que", "mai que", "maique", "maike", "que")


def consertar_mike_vosk(texto):
    """'mas que conta uma piada' -> 'mike conta uma piada' (so no comeco da frase)."""
    t = (texto or "").strip()
    for jeito in COMO_O_VOSK_ESCREVE_MIKE:
        if t == jeito or t.startswith(jeito + " "):
            return "mike" + t[len(jeito):]
    return t


PASTA_CACHE = os.path.join(config.PASTA_DADOS, "fala_cache")
_FIM = object()


def frases_de(texto):
    """Divide um texto em frases para falar uma de cada vez (junta pedacinhos muito curtos)."""
    partes = re.split(r"(?<=[.!?])\s+", (texto or "").strip())
    out = []
    for p in partes:
        if not p:
            continue
        if out and len(out[-1]) < 15:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


class Voz:
    def __init__(self, pico, teclado=False, ao_mudar_legenda=None):
        self.pico = pico
        self.teclado = teclado
        self.legenda = ao_mudar_legenda or (lambda t: None)
        self._vosk = None
        self._mixer = None
        self._tts_offline = None
        self.estado = ""                    # ouvindo / pensando / falando (para a legenda)
        self._falas = 0                     # conta as falas: se falou enquanto ouvia, o audio e descartado
        self._trava_fala = threading.RLock()     # duas falas ao mesmo tempo: uma espera a outra
        if not teclado:
            import speech_recognition as sr
            self.sr = sr
            self.rec = sr.Recognizer()
            self.rec.dynamic_energy_threshold = True
            self.mic = sr.Microphone(device_index=_achar_microfone(sr, config.MICROFONE))
            print("Ajustando ao barulho do ambiente, fique em silencio 1 segundo...")
            self.rec.pause_threshold = config.PAUSA_FIM_DA_FRASE   # silencio que encerra a frase (padrao 0,8 s)
            self.rec.non_speaking_duration = min(0.4, config.PAUSA_FIM_DA_FRASE)
            with self.mic as fonte:
                self.rec.adjust_for_ambient_noise(fonte, duration=1)

    # ---------------------------------------------------------------- ouvir
    def ouvir(self, segundos=config.SEGUNDOS_ESPERANDO_FALA, limite=10):
        """Devolve o que foi dito ('' se nada)."""
        self.pico.cor("verde")
        self.estado = "ouvindo"
        falas_antes = self._falas
        if self.teclado:
            try:
                texto = input("voce> ").strip()
            except EOFError:
                texto = "tchau programa"      # fim da entrada: fecha de verdade
            self.legenda("voce: " + texto)
            return texto
        sr = self.sr
        try:
            with self.mic as fonte:
                audio = self.rec.listen(fonte, timeout=segundos, phrase_time_limit=limite)
        except sr.WaitTimeoutError:
            return ""
        if self._falas != falas_antes or self.estado == "falando":
            return ""                   # o Mike falou sozinho enquanto ouvia: o audio e a voz dele
        self.pico.cor("amarelo")
        self.estado = "pensando"
        texto = ""
        try:
            if config.RECONHECIMENTO == "vosk":
                texto = self._vosk_reconhecer(audio)
            else:
                texto = self.rec.recognize_google(audio, language="pt-BR")
        except sr.UnknownValueError:
            texto = ""
        except sr.RequestError:
            if os.path.isdir(config.PASTA_MODELO_VOSK):
                print("[voz] sem internet, usando Vosk")
                texto = self._vosk_reconhecer(audio)
            else:
                self.pico.cor("vermelho")
                print("[voz] sem internet e sem modelo Vosk (veja o README)")
        if texto:
            print("voce:", texto)
            self.legenda("voce: " + texto)
        return texto

    def _vosk_reconhecer(self, audio):
        if self._vosk is None:
            from vosk import Model, SetLogLevel
            SetLogLevel(-1)
            self._vosk = Model(config.PASTA_MODELO_VOSK)
        from vosk import KaldiRecognizer
        rec = KaldiRecognizer(self._vosk, 16000)
        rec.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
        return consertar_mike_vosk(json.loads(rec.FinalResult()).get("text", ""))

    # ---------------------------------------------------------------- falar
    def falar(self, texto, levantar_mic=True):
        """texto pode ser uma string ou uma sequencia de frases (ex.: a IA respondendo aos poucos)."""
        frases = frases_de(texto) if isinstance(texto, str) else texto
        with self._trava_fala:
            self._falas += 1
            anterior, self.estado = self.estado, "falando"
            self.pico.cor("azul")
            if levantar_mic:
                self.pico.mover(MIC=config.MIC_CIMA)
            try:
                self._falar_frases(frases)
            except Exception as e:
                print("[voz] nao consegui falar (", e, ") - o texto esta escrito acima")
            finally:
                if levantar_mic:
                    self.pico.mover(MIC=config.MIC_BAIXO)
                self._falas += 1
                self.estado = anterior if anterior != "falando" else ""

    def _falar_frases(self, frases):
        fila = queue.Queue(maxsize=3)
        usar_gtts = config.FALA == "gtts"

        def gerar():                                  # prepara a proxima frase enquanto a atual toca
            try:
                for f in frases:
                    f = (f or "").strip()
                    if not f:
                        continue
                    arq = None
                    if usar_gtts:
                        try:
                            arq = self._mp3(f)
                        except Exception as e:
                            print("[voz] gTTS falhou (", type(e).__name__, "), usando voz offline")
                    fila.put((f, arq))
            except Exception as e:                    # ex.: a IA caiu no meio da resposta
                print("[voz] parei no meio:", e)
            fila.put(_FIM)

        threading.Thread(target=gerar, daemon=True).start()
        dito = ""
        while True:
            item = fila.get()
            if item is _FIM:
                break
            frase, arq = item
            print("mike:", frase)
            dito = (dito + " " + frase).strip()
            self.legenda("mike: " + dito)
            if arq:
                self._tocar(arq)
            else:
                self._falar_offline(frase)

    def _mp3(self, frase):
        """Gera (ou pega do cache) o mp3 de uma frase."""
        from gtts import gTTS
        guardar = len(frase) <= 160
        if guardar:
            os.makedirs(PASTA_CACHE, exist_ok=True)
            arq = os.path.join(PASTA_CACHE, hashlib.md5(frase.encode()).hexdigest() + ".mp3")
            if os.path.exists(arq):
                return arq
        else:
            arq = os.path.join(tempfile.gettempdir(), f"mike_fala_{time.time_ns()}.mp3")
        tmp = arq + ".tmp"
        gTTS(frase, lang=config.IDIOMA).save(tmp)
        os.replace(tmp, arq)
        return arq

    def _tocar(self, arq):
        if self._mixer is None:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            from pygame import mixer
            mixer.init()
            self._mixer = mixer
        m = self._mixer.music
        m.load(arq)
        m.play()
        while m.get_busy():
            time.sleep(0.02)
        m.unload()
        if not arq.startswith(PASTA_CACHE):
            try:
                os.remove(arq)
            except OSError:
                pass

    def preparar(self, frases):
        """Gera em segundo plano o audio das frases fixas, para elas sairem na hora."""
        if config.FALA != "gtts":
            return

        def laco():
            for f in frases:
                for parte in frases_de(f):
                    try:
                        self._mp3(parte)
                    except Exception:
                        return                        # sem internet: deixa para la
        threading.Thread(target=laco, daemon=True).start()

    def _falar_offline(self, texto):
        import pyttsx3
        if self._tts_offline is None:
            self._tts_offline = pyttsx3.init()
            for v in self._tts_offline.getProperty("voices"):
                if "portug" in (v.name or "").lower() or "pt" in str(getattr(v, "languages", "")).lower():
                    self._tts_offline.setProperty("voice", v.id)
                    break
        self._tts_offline.say(texto)
        self._tts_offline.runAndWait()

    # ---------------------------------------------------------------- perguntas rapidas
    def perguntar(self, pergunta, tentativas=2):
        for _ in range(tentativas):
            self.falar(pergunta)
            r = self.ouvir()
            if r:
                return r
            pergunta = "Não ouvi. " + pergunta
        return ""

    def sim(self, pergunta):
        from comandos import normalizar
        r = normalizar(self.perguntar(pergunta))
        return any(p in r.split() for p in ("sim", "pode", "claro", "quero", "isso", "manda", "bora", "s"))


def _achar_microfone(sr, parte_do_nome):
    """Escolhe o microfone pelo nome (config.MICROFONE, ex. "USB"). None = o padrao do Windows."""
    if not parte_do_nome:
        return None
    try:
        nomes = sr.Microphone.list_microphone_names()
    except Exception:
        return None
    for i, n in enumerate(nomes):
        if parte_do_nome.lower() in (n or "").lower():
            print(f"[voz] usando o microfone {i}: {n}")
            return i
    print(f"[voz] nao achei microfone com '{parte_do_nome}'. Tem: " + " | ".join(dict.fromkeys(nomes)))
    return None
