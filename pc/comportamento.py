"""O que o Mike faz sozinho, sem ninguem pedir (roda em paralelo com a voz):

* reconhece um rosto conhecido -> acena e fala "Oi, <nome>!"
* chega alguem novo -> convida para brincar
* voce sorri -> ele pisca e comenta
* voce pisca um olho -> ele pisca de volta ; cara de susto -> ele se assusta junto
* gente na frente e ninguem pedindo nada -> ele puxa assunto
* ninguem aparece por um tempo -> esquece a conversa e cochila; quando alguem aparece, acorda
* dormindo ("Mike, dorme") com gente na frente por muito tempo -> acorda sozinho

So age quando o Mike esta livre: nao interrompe um comando, nao age dormindo
nem nos modos de camera que usam a mao/braco/corpo. Liga e desliga cada coisa no config.py.
Nenhuma frase daqui tem a palavra "Mike" (para ele nao se chamar sozinho pelo microfone).
"""
import random
import threading
import time
from collections import deque

import config

FRASES_SORRISO = [
    "Que sorriso bonito! Quase tão bonito quanto o meu.",
    "Esse sorriso aí eu gostei!",
    "Sorriu pra mim? Tô vendo, hein.",
    "Sorriso detectado. Nível de fofura: alto.",
    "Assim você me deixa sem graça.",
]
FRASES_ACORDAR = ["Opa! Eu não estava dormindo, juro.", "Hum? Ah, oi! Chegou gente!", "Acordei! O que eu perdi?"]
FRASES_SUSTO = ["Que cara de susto! Fui eu?", "Aaah! Não me assusta assim!", "Calma, eu sou do bem!"]
FRASES_PISCADA = ["Pisquei de volta!", "Essa piscadinha foi pra mim?", "Eu também sei piscar, viu?"]
CONVITES = [
    "Oi! Quer brincar comigo? Fala o meu nome e pede pedra, papel e tesoura.",
    "Olá, visitante! Me chama pelo nome e pede: duelo de olhar. Eu nunca perco.",
    "Oi oi! Me chama pelo nome e pede para eu tirar uma foto com você.",
    "Chegou gente nova! Me chama pelo nome e pergunta qualquer coisa.",
    "Oi! Me chama pelo nome e fala: se apresenta. Eu conto tudo sobre mim.",
]
PUXAR_ASSUNTO = [
    "Tá todo mundo quieto... Sabia que eu sei jogar adivinha o número? É só me chamar.",
    "Ei, quer ver um truque? Me chama pelo nome e pede: conta nos dedos.",
    "Eu estou aqui, hein! Me pede uma piada.",
    "Psiu! Quer apostar que eu ganho no duelo de olhar?",
    "Sabia que eu fui impresso em 3D? Pergunta como eu fui feito!",
]
FRASES_COCEGAS = [
    "Rá rá rá! Para, eu sinto cócegas!",
    "Ei! Aí não, aí dá cócegas!",
    "Hihihi! Quem mandou mexer na minha cabeça?",
    "Cuidado, eu sou um robô sensível!",
    "Opa! Gostou da minha cabeça? Foi impressa em 3D.",
]


def cocegas(m):
    """Encostaram no sensor de toque da cabeca: o Mike ri e se mexe."""
    o = m.olho
    o.piscar(time.time(), 2)

    def sacudir():
        for x in (0.15, 0.85, 0.2, 0.8, 0.5):
            o.olhar(time.time(), x, 0.4, 0.3)
            time.sleep(0.25)
    threading.Thread(target=sacudir, daemon=True).start()
    m.pico.arcoiris()
    m.voz.falar(random.choice(FRASES_COCEGAS), levantar_mic=False)


class Comportamento(threading.Thread):
    def __init__(self, m):
        super().__init__(daemon=True)
        self.m = m
        self.cochilando = False
        agora = time.time()
        self._ultimo_rosto = agora
        self._sumiu_desde = None               # desde quando nao tem ninguem
        self._ultimo_sorriso = 0.0
        self._ultimo_susto = 0.0
        self._piscada_vista = 0.0
        self._ultimo_convite = 0.0
        self._ultimo_assunto = agora
        self._dormindo_desde = None
        self._esqueceu = True
        self._cumprimentados = {}                  # nome -> quando
        self._votos = deque(maxlen=6)
        self._reconhecedor = None
        self._ultima_checagem = 0.0

    # ---------------------------------------------------------------- chamado pelo mike.py
    def acordar(self, falar=False):
        if not self.cochilando:
            return
        self.cochilando = False
        self._ultimo_rosto = time.time()
        if not self.m.dormindo:
            self.m.olho.dormindo = False
        self.m.olho.piscar(time.time(), 2)
        self.m.pico.cor("verde")
        print("[mike] acordou do cochilo")
        if falar:
            self._falar(random.choice(FRASES_ACORDAR))

    # ---------------------------------------------------------------- laco
    def run(self):
        while self.m.rodando:
            time.sleep(0.2)
            try:
                self._passo()
            except Exception as e:                   # nunca derruba o Mike por causa disso
                print("[comportamento] erro:", e)
                time.sleep(2)

    def _passo(self):
        m, cam, agora = self.m, self.m.camera, time.time()
        if cam is None:
            return
        rosto = cam.rosto_recortado(1.0) if cam.modo == "olhos" else None
        tem_gente = rosto is not None or cam.modo != "olhos"

        # dormindo de proposito ("Mike, dorme")
        if m.dormindo:
            self.cochilando = False
            if not tem_gente or not config.ACORDAR_SOZINHO_APOS:
                self._dormindo_desde = None
                return
            self._dormindo_desde = self._dormindo_desde or agora
            if agora - self._dormindo_desde > config.ACORDAR_SOZINHO_APOS:
                self._dormindo_desde = None
                if self._com_trava(lambda: self._acordar_do_sono()):
                    pass
            return
        self._dormindo_desde = None

        if cam.modo != "olhos":                      # jogo ou imitacao rolando: so marca que tem gente
            self._ultimo_rosto = agora
            self._sumiu_desde = None
            return

        # chegou / saiu gente
        if rosto is not None:
            chegou = self._sumiu_desde is not None and agora - self._sumiu_desde > 20
            self._ultimo_rosto = agora
            self._sumiu_desde = None
            self._esqueceu = False
        else:
            self._sumiu_desde = self._sumiu_desde or agora
            chegou = False
            if (not self._esqueceu and config.ESQUECER_CONVERSA_APOS
                    and agora - self._sumiu_desde > config.ESQUECER_CONVERSA_APOS):
                m.ia.esquecer()
                self._esqueceu = True
                print("[mike] ninguem por perto: esqueci a conversa")

        # cochilo
        if self.cochilando:
            if rosto is not None:
                self._com_trava(lambda: self.acordar(falar=True)) or self.acordar()
                self._ultimo_convite = agora               # acordar ja e o "oi"
                self._ultimo_assunto = agora
            return
        if config.COCHILAR_APOS and agora - self._ultimo_rosto > config.COCHILAR_APOS:
            self.cochilando = True
            m.olho.dormindo = True
            m.pico.cor("apagado")
            print("[mike] ninguem por perto, cochilando...")
            return
        if rosto is None:
            return

        # piscadinha: pisca de volta (so o olho, nao precisa esperar ninguem)
        if cam.piscou_t > self._piscada_vista:
            self._piscada_vista = cam.piscou_t
            if agora - cam.piscou_t < 1.0:
                m.olho.piscar(agora + 0.2)
                if random.random() < 0.35:
                    self._com_trava(lambda: self._falar(random.choice(FRASES_PISCADA)))

        # susto
        if cam.surpreso() and agora - self._ultimo_susto > 30:
            if self._com_trava(self._reagir_susto):
                self._ultimo_susto = time.time()
                return

        # rosto conhecido -> acena
        reconhecido = False
        if config.ACENAR_PARA_CONHECIDOS and agora - self._ultima_checagem > 0.4:
            self._ultima_checagem = agora
            reconhecido = self._reconhecer(rosto, agora)
        if reconhecido:
            self._ultimo_convite = self._ultimo_assunto = time.time()
            return

        # gente nova chegou -> convida
        if (config.CONVIDAR_VISITANTES and chegou and agora - self._ultimo_convite > 60
                and agora - m.ultima_interacao > 20):
            if self._com_trava(lambda: self._convidar()):
                self._ultimo_convite = self._ultimo_assunto = time.time()
                return

        # sorriso
        if (config.REAGIR_AO_SORRISO and cam.sorrindo()
                and agora - self._ultimo_sorriso > config.SORRISO_INTERVALO):
            if self._com_trava(self._reagir_sorriso):
                self._ultimo_sorriso = time.time()
                return

        # gente parada na frente e ninguem pedindo nada -> puxa assunto
        if (config.ANIMAR_SE_PARADO and agora - m.ultima_interacao > config.ANIMAR_SE_PARADO
                and agora - self._ultimo_assunto > config.ANIMAR_SE_PARADO):
            if self._com_trava(self._puxar_assunto):
                self._ultimo_assunto = time.time()

    def _reconhecer(self, rosto, agora):
        """Devolve True se cumprimentou alguem agora."""
        if self._reconhecedor is None:
            import rostos
            self._reconhecedor = rostos.Reconhecedor()
        self._votos.append(self._reconhecedor.nome(rosto))
        nomes = [n for n in self._votos if n]
        if not nomes:
            return False
        nome = max(set(nomes), key=nomes.count)
        if nomes.count(nome) < 4:                    # precisa ver a mesma pessoa varias vezes
            return False
        if agora - self._cumprimentados.get(nome, -1e9) < config.CUMPRIMENTAR_DE_NOVO_APOS:
            return False
        if self._com_trava(lambda: self._cumprimentar(nome)):
            self._cumprimentados[nome] = time.time()
            self._votos.clear()
            return True
        return False

    # ---------------------------------------------------------------- acoes
    def _cumprimentar(self, nome):
        from habilidades import acenar
        print(f"[mike] reconheci {nome}")
        self.m.pico.cor("rosa")
        threading.Thread(target=acenar, args=(self.m, "", False), daemon=True).start()
        self._falar(random.choice([f"Oi, {nome.capitalize()}!", f"Olha quem chegou! Oi, {nome.capitalize()}!",
                                   f"{nome.capitalize()}! Que bom te ver."]))
        time.sleep(1.5)

    def _convidar(self):
        from habilidades import acenar
        threading.Thread(target=acenar, args=(self.m, "", False), daemon=True).start()
        self.m.olho.piscar(time.time())
        self._falar(random.choice(CONVITES))

    def _reagir_sorriso(self):
        self.m.olho.piscar(time.time(), 2)
        self.m.pico.arcoiris()
        self._falar(random.choice(FRASES_SORRISO))

    def _reagir_susto(self):
        o = self.m.olho
        for i in range(3):
            o.piscar(time.time() + i * 0.25)
        o.olhar(time.time(), random.choice((0.1, 0.9)), 0.3, 0.8)
        self._falar(random.choice(FRASES_SUSTO))

    def _puxar_assunto(self):
        self.m.olho.olhar(time.time(), random.choice((0.2, 0.8)), 0.4, 1.0)
        self._falar(random.choice(PUXAR_ASSUNTO))

    def _acordar_do_sono(self):
        m = self.m
        m.dormindo = False
        m.olho.dormindo = False
        m.olho.piscar(time.time(), 2)
        m.pico.cor("verde")
        self._falar("Bocejo... Já dormi demais. Oi, gente!")

    def _falar(self, texto):
        self.m.voz.falar(texto, levantar_mic=False)

    def _com_trava(self, acao, esperar=False):
        """Roda `acao` so se o Mike nao estiver fazendo outra coisa. Devolve True se rodou."""
        trava = self.m.acao
        if not trava.acquire(blocking=esperar):
            return False
        try:
            acao()
            return True
        finally:
            trava.release()
