"""Ouvir e falar.

    voz = Voz(pico)            # microfone de verdade
    voz = Voz(pico, teclado=True)   # para testar sem microfone: voce digita, ele fala
    texto = voz.ouvir()
    voz.falar("Oi!")

Ouvir: Google (precisa de internet) ou Vosk (offline). Se o Google falhar por falta de internet
e o modelo do Vosk existir, troca sozinho.
Falar: gTTS (voz do Google) ou pyttsx3 (voz do Windows, offline). Se o gTTS falhar, usa o pyttsx3.
Enquanto fala, o Mike levanta o braco do microfone.
"""
import json
import os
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
        texto = (texto or "").strip()
        if not texto:
            return
        with self._trava_fala:
            self._falas += 1
            anterior, self.estado = self.estado, "falando"
            try:
                self._falar(texto, levantar_mic)
            finally:
                self._falas += 1
                self.estado = anterior if anterior != "falando" else ""

    def _falar(self, texto, levantar_mic):
        print("mike:", texto)
        self.legenda("mike: " + texto)
        self.pico.cor("azul")
        if levantar_mic:
            self.pico.mover(MIC=config.MIC_CIMA)
        try:
            if config.FALA == "gtts":
                try:
                    self._falar_gtts(texto)
                except Exception as e:
                    print("[voz] gTTS falhou (", e, "), usando voz offline")
                    self._falar_offline(texto)
            else:
                self._falar_offline(texto)
        except Exception as e:
            print("[voz] nao consegui falar (", e, ") - o texto esta escrito acima")
        finally:
            if levantar_mic:
                self.pico.mover(MIC=config.MIC_BAIXO)

    def _falar_gtts(self, texto):
        from gtts import gTTS
        if self._mixer is None:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            from pygame import mixer
            mixer.init()
            self._mixer = mixer
        arq = os.path.join(tempfile.gettempdir(), f"mike_fala_{time.time_ns()}.mp3")
        gTTS(texto, lang=config.IDIOMA).save(arq)
        m = self._mixer.music
        m.load(arq)
        m.play()
        while m.get_busy():
            time.sleep(0.05)
        m.unload()
        try:
            os.remove(arq)
        except OSError:
            pass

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
