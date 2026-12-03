"""Tudo o que o Mike sabe fazer. Cada habilidade e uma funcao (m, texto).

    m      -> o Mike (m.voz, m.pico, m.camera, m.olho, m.ia ...), veja mike.py
    texto  -> a frase depois de "Mike", ja normalizada (sem acento, minuscula)

Para criar uma habilidade nova: escreva a funcao e coloque uma linha na lista COMANDOS no fim.
"""
import os
import random
import time
import urllib.parse
import webbrowser
from datetime import datetime

import config
from comandos import Comando, calcular, depois_de, normalizar, numero_falado

DIAS = ["segunda-feira", "terca-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sabado", "domingo"]
MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro",
         "outubro", "novembro", "dezembro"]
ARQ_AGENDA = os.path.join(config.PASTA_DADOS, "agenda.txt")
BRACO_DESCANSO = {"S1": 90, "S2": 10, "S3": 90, "F1": 0, "F2": 0, "F3": 0, "F4": 0}


# ====================================================================== conversa basica
def oi(m, t):
    acenar(m, t, falar=False)
    m.voz.falar(random.choice([
        "Oi! Eu sou o Mike, o assistente mais bonito desta mesa.",
        "E ai! Mike na area. Fala comigo!",
        "Oi oi! Tava com saudade. Mentira, eu sou um robô. Mas tava sim.",
    ]))


def quem_e_voce(m, t):
    m.voz.falar("Eu sou o Mike! Um olho, dois braços, zero modestia. Fui feito por estudantes "
                "e sei conversar, contar piada, fazer conta, cuidar da sua agenda e imitar o seu braço.")


def ajuda(m, t):
    m.voz.falar("Fala Mike e depois o que você quer. Por exemplo: que horas são, quanto é 7 vezes 8, "
                "conta uma piada, minha sorte, anota na agenda, lê a agenda, como está o clima, "
                "pesquisa alguma coisa, le esse texto, jogo da velha, pedra papel e tesoura, me imita, "
                "copia meus dedos, mostra três dedos, quantos dedos, se apresenta, tira uma foto, duelo de olhar, "
                "adivinha o número, Mike mandou, me avisa em 5 minutos, quantas pessoas, aprende meu rosto, "
                "quem sou eu, dorme, ou qualquer pergunta que eu respondo com a minha inteligência.")


def tchau(m, t):
    if config.MODO_EVENTO and "programa" not in t:
        acenar(m, t, falar=False)
        m.voz.falar(random.choice(["Tchau! Volta depois!", "Até mais! Foi um prazer.", "Tchau tchau! Conta pros amigos de mim."]))
        m.ia.esquecer()
        return
    m.voz.falar(random.choice(["Tchau! Até a próxima.", "Fui! Não esquece de mim.", "Desligando o charme. Tchau!"]))
    m.rodando = False


def papagaio(m, t):
    frase = depois_de(t, ["repete", "repita", "fala", "diga", "papagaio"])
    if not frase:
        frase = m.voz.perguntar("Fala que eu repito.")
    m.voz.falar(frase or "Hmm, você não falou nada.")


# ====================================================================== hora, data, contas
def hora(m, t):
    a = datetime.now()
    h = "uma hora" if a.hour in (1, 13) else f"{a.hour} horas"
    m.voz.falar(f"Agora são {h} e {a.minute} minutos." if a.minute else f"Agora são {h} em ponto.")


def data(m, t):
    a = datetime.now()
    m.voz.falar(f"Hoje é {DIAS[a.weekday()]}, {a.day} de {MESES[a.month - 1]} de {a.year}.")


def conta(m, t):
    r = calcular(t)
    if r is None:
        t = m.voz.perguntar("Qual é a conta? Fala tipo: 12 vezes 7.")
        r = calcular(t)
    if r is None:
        m.voz.falar("Essa conta eu não entendi. Fala dois números e mais, menos, vezes ou dividido.")
    else:
        mostrar = r == int(r) and 1 <= r <= 4
        if mostrar:
            import gestos
            m.pico.mover(**gestos.mao_numero(int(r)))
        m.voz.falar(f"Dá {numero_falado(r)}. Fácil, eu sou um gênio.")
        if mostrar:
            time.sleep(1.0)
            m.pico.mover(**{k: BRACO_DESCANSO[k] for k in ("F1", "F2", "F3", "F4")})


# ====================================================================== diversao
PIADAS = [
    "Por que o robô foi ao médico? Porque estava com um vírus. Mas era só um bug de fim de semana.",
    "Qual é o doce preferido do computador? Bolo de chip.",
    "O que o zero disse para o oito? Que cinto bonito!",
    "Por que o livro de matemática estava triste? Porque tinha muitos problemas.",
    "Sabe por que eu só tenho um olho? Pra não ter que piscar duas vezes para os meus fãs.",
    "Qual é o cúmulo da preguiça? Pedir para o robô piscar por você.",
    "Por que o tomate não consegue dormir? Porque a alface fica conversando a noite toda.",
    "O que a impressora 3D falou para a peça torta? Calma, na próxima camada melhora.",
    "Por que o servo motor foi para a terapia? Porque vivia girando em círculos.",
    "O que o pato disse para a pata? Vem quá.",
    "Por que a planta não vai ao dentista? Porque já tem raiz tratada.",
    "Qual é o animal mais antigo? A zebra, porque é em preto e branco.",
    "O que o wifi falou para o roteador? Sem você eu fico sem sinal.",
    "Por que o lápis foi para a escola? Para ficar mais afiado.",
    "Sabe qual é o contrário de volátil? Vem cá sobrinho.",
]
SORTES = [
    "Hoje é um ótimo dia para terminar aquele projeto que você está enrolando.",
    "Alguem vai te fazer rir hoje. Provavelmente eu.",
    "Uma surpresa boa está chegando. Pode ser só um lanche, mas é boa.",
    "Seu esforço vai aparecer. Igual eu: impossível não notar.",
    "Coragem! Até um olho só enxerga longe quando quer.",
    "O erro de hoje é a história engraçada de amanhã.",
    "Beba água. Os robôs não precisam, mas você precisa.",
    "Uma ideia genial vai aparecer quando você menos esperar. Anota ela!",
    "Quem imprime com paciência não precisa de suporte.",
    "Sua sorte de hoje: dez de dez. Confia no Mike.",
]
_ja_ditas = {"piada": [], "sorte": []}


def _sorteia(lista, chave):
    usadas = _ja_ditas[chave]
    if len(usadas) >= len(lista):
        usadas.clear()
    escolha = random.choice([x for x in lista if x not in usadas])
    usadas.append(escolha)
    return escolha


def piada(m, t):
    m.voz.falar(_sorteia(PIADAS, "piada"))
    m.olho.piscar(time.time(), 2)


def sorte(m, t):
    m.pico.arcoiris()
    m.voz.falar("Deixa eu ver o seu futuro com o meu olho mágico...")
    m.olho.olhar(time.time(), 0.5, 0.2, 1.5)
    time.sleep(1.2)
    m.voz.falar(_sorteia(SORTES, "sorte"))


def jogo_da_velha(m, t):
    import jogo_da_velha as jv
    m.voz.falar("Bora! Você é o X. Clica na casa ou usa o teclado numerico. Boa sorte, vai precisar.")
    jv.jogar(m)


# ====================================================================== agenda
def agenda_anotar(m, t):
    item = depois_de(t, ["anota na agenda", "adiciona na agenda", "coloca na agenda", "anota", "lembrete"])
    if not item:
        item = m.voz.perguntar("O que eu anoto na agenda?")
    if not item:
        m.voz.falar("Não ouvi nada, deixei a agenda como estava.")
        return
    with open(ARQ_AGENDA, "a", encoding="utf-8") as f:
        f.write(datetime.now().strftime("%d/%m %H:%M - ") + item + "\n")
    m.voz.falar(f"Anotado: {item}.")


def agenda_ler(m, t):
    itens = []
    if os.path.exists(ARQ_AGENDA):
        with open(ARQ_AGENDA, encoding="utf-8") as f:
            itens = [l.strip() for l in f if l.strip()]
    if not itens:
        m.voz.falar("Sua agenda está vazia. Vida boa, hein?")
        return
    m.voz.falar(f"Você tem {len(itens)} {'item' if len(itens) == 1 else 'itens'} na agenda.")
    for i in itens:
        m.voz.falar(i.split(" - ", 1)[-1])


def agenda_limpar(m, t):
    if m.voz.sim("Tem certeza que eu apago a agenda inteira?"):
        open(ARQ_AGENDA, "w", encoding="utf-8").close()
        m.voz.falar("Agenda limpinha.")
    else:
        m.voz.falar("Ok, não apaguei nada.")


# ====================================================================== internet
def clima(m, t):
    import requests
    chave = os.environ.get("OPENWEATHER_KEY")
    cidade = depois_de(t, ["em", "no", "na"]) or config.CIDADE_PADRAO
    if not chave:
        return _clima_sem_chave(m, cidade)
    try:
        d = requests.get("https://api.openweathermap.org/data/2.5/weather",
                         params={"q": cidade if "," in cidade else cidade + ",BR", "appid": chave, "lang": "pt_br", "units": "metric"}, timeout=8).json()
    except Exception:
        return _clima_sem_chave(m, cidade)
    if str(d.get("cod")) != "200":
        return _clima_sem_chave(m, cidade)
    temp, desc, umid = d["main"]["temp"], d["weather"][0]["description"], d["main"]["humidity"]
    cidade = d.get("name") or cidade.title()
    dica = " Leva guarda-chuva!" if "chuva" in desc else (" Passa protetor!" if temp > 28 else "")
    m.voz.falar(f"Em {cidade} está fazendo {temp:.0f} graus, {desc}, umidade de {umid} por cento.{dica}")


def _clima_sem_chave(m, cidade):
    import apis
    r = apis.clima(cidade)
    if not r:
        m.voz.falar("Sem internet eu não consigo olhar o céu. Olha pela janela!")
        return
    nome, temp, desc, umid = r
    dica = " Leva guarda-chuva!" if "chuva" in desc or "garoa" in desc else (" Passa protetor!" if temp > 28 else "")
    m.voz.falar(f"Em {nome} está fazendo {temp:.0f} graus, {desc}, umidade de {umid:.0f} por cento.{dica}")


def pesquisar(m, t):
    termo = depois_de(t, ["pesquisa sobre", "pesquisar sobre", "pesquisa", "pesquisar", "procura", "procurar", "google"])
    if not termo:
        termo = m.voz.perguntar("O que eu pesquiso?")
    if not termo:
        return
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(termo))
    m.voz.falar(f"Abri a pesquisa sobre {termo}.")


def formula1(m, t):
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote("formula 1 próxima corrida"))
    m.voz.falar("Vrum vrum! Abri as notícias da Fórmula 1 no navegador.")


def email(m, t):
    import smtplib
    import ssl
    from email.message import EmailMessage
    usuario, senha = os.environ.get("EMAIL_USUARIO"), os.environ.get("EMAIL_SENHA")
    if not usuario or not senha:
        m.voz.falar("Para mandar e-mail eu preciso do EMAIL_USUARIO e EMAIL_SENHA no arquivo ponto env.")
        return
    m.voz.falar("Digita no computador o e-mail de quem vai receber.")
    para = input("e-mail do destinatario: ").strip()
    if "@" not in para:
        m.voz.falar("Esse e-mail não parece certo. Cancelei.")
        return
    assunto = m.voz.perguntar("Qual é o assunto?")
    partes = []
    while True:
        p = m.voz.perguntar("Pode falar a mensagem." if not partes else "Mais alguma coisa? Se não, fala pronto.")
        if not p or normalizar(p) in ("pronto", "nao", "so isso", "acabou", "sair"):
            break
        partes.append(p)
    if not partes:
        m.voz.falar("Mensagem vazia, cancelei.")
        return
    print(f"\nPara: {para}\nAssunto: {assunto}\n\n" + "\n".join(partes) + "\n")
    if not m.voz.sim(f"Vou mandar para {para}. Posso enviar?"):
        m.voz.falar("Ok, não enviei.")
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = usuario, para, assunto or "Mensagem do Mike"
    msg.set_content("\n".join(partes) + "\n\n-- enviado pelo Mike")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
        s.login(usuario, senha)
        s.send_message(msg)
    m.voz.falar("E-mail enviado!")


# ====================================================================== camera
_ocr = None


def ler_texto(m, t):
    global _ocr
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    try:
        import easyocr
    except ImportError:
        m.voz.falar("Falta instalar o easyocr para eu ler. Olha o README.")
        return
    if _ocr is None:
        m.voz.falar("Ligando meus óculos de leitura, só um segundo...")
        _ocr = easyocr.Reader(["pt"], verbose=False)
    m.voz.falar("Mostra o texto para a câmera. Três, dois, um.")
    import cv2
    img = m.camera.quadro()
    m.pico.cor("branco")
    m.olho.piscar(time.time())
    if img is None:
        m.voz.falar("Não consegui tirar a foto.")
        return
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    texto = " ".join(_ocr.readtext(cinza, detail=0)).strip()
    m.voz.falar(("Está escrito: " + texto) if texto else "Não achei nenhum texto. Chega mais perto.")


def aprender_rosto(m, t):
    import rostos
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    nome = depois_de(t, ["meu nome e", "eu sou o", "eu sou a", "eu sou"]) or m.voz.perguntar("Qual é o seu nome?")
    nome = (nome or "").split()[0] if nome else ""
    if not nome:
        return
    m.voz.falar(f"Prazer, {nome}! Olha para mim e mexe um pouco a cabeça.")
    n = rostos.capturar(m.camera, nome)
    if n < 10:
        m.voz.falar("Não consegui ver bem o seu rosto. Vamos tentar de novo com mais luz?")
        return
    m.voz.falar("Pronto, deixa eu estudar...")
    rostos.treinar()
    m.voz.falar(f"Agora eu nunca mais esqueço você, {nome}.")


def quem_sou_eu(m, t):
    import rostos
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    nome = rostos.reconhecer(m.camera)
    if nome:
        m.voz.falar(f"Você é {nome.capitalize()}! Acertei, né?")
    else:
        m.voz.falar("Hmm, não te conheco ainda. Fala: Mike, aprende meu rosto.")


def imitar(m, t):
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    m.voz.falar("Modo imitação ligado! Mexe o braço que eu copio. Para parar, fala: Mike, para.")
    m.camera.modo = "imitar"


def parar(m, t):
    if m.camera:
        m.camera.modo = "olhos"
    m.pico.mover(**BRACO_DESCANSO, MIC=config.MIC_BAIXO)
    m.voz.falar("Parei.")


# ====================================================================== movimentos
def _braco_livre(m):
    """Animacoes só mexem no braço se a imitação não estiver usando ele."""
    if m.camera and m.camera.modo == "imitar":
        m.camera.modo = "olhos"


def levantar_bracos(m, t):
    _braco_livre(m)
    m.pico.mover(S2=100, S3=20, MIC=config.MIC_CIMA)
    m.voz.falar("Braços para cima!", levantar_mic=False)


def abaixar_bracos(m, t):
    m.pico.mover(**BRACO_DESCANSO, MIC=config.MIC_BAIXO)
    m.voz.falar("Braços para baixo.", levantar_mic=False)


def acenar(m, t, falar=True):
    _braco_livre(m)
    m.pico.mover(S1=90, S2=90, S3=60, F1=0, F2=0, F3=0, F4=0)
    time.sleep(0.6)
    for _ in range(3):
        m.pico.mover(S3=30)
        time.sleep(0.35)
        m.pico.mover(S3=80)
        time.sleep(0.35)
    m.pico.mover(**BRACO_DESCANSO)
    if falar:
        m.voz.falar("Tchauzinho! Ou oi. Serve para os dois.", levantar_mic=False)


def piscadinha(m, t):
    m.olho.piscar(time.time())
    m.voz.falar("Pisquei pra você.", levantar_mic=False)


def danca_67(m, t):
    """Dancinha do 67: as maos sobem e descem alternadas, olho rolando, LED arco-iris."""
    _braco_livre(m)
    m.pico.arcoiris()
    m.voz.falar("Seis sete!", levantar_mic=False)
    agora = time.time()
    for i in range(6):
        if i % 2 == 0:
            m.pico.mover(S1=60, S3=40, MIC=config.MIC_CIMA * 0.3)
        else:
            m.pico.mover(S1=110, S3=80, MIC=config.MIC_CIMA * 0.8)
        m.olho.olhar(time.time(), 0.15 if i % 2 else 0.85, 0.5, 0.4)
        time.sleep(0.4)
    m.pico.mover(**BRACO_DESCANSO, MIC=config.MIC_BAIXO)
    m.olho.piscar(agora + 3, 2)


def dormir(m, t):
    m.voz.falar("Vou tirar um cochilo. Para me acordar, fala: Mike, acorda.")
    m.olho.dormindo = True
    m.dormindo = True
    m.pico.cor("apagado")


# ====================================================================== mao: jogos e dedos
def _ler_mao(m, segundos=1.5, funcao=None):
    """Le a sua mao pela camera por alguns segundos e devolve o resultado mais votado de funcao(curl)."""
    import gestos
    votos, fim = [], time.time() + segundos
    while time.time() < fim:
        curl = m.camera.mao(0.3)
        if curl is not None:
            votos.append(funcao(curl))
        time.sleep(0.08)
    return gestos.mais_votado(votos)


def _modo_mao(m):
    """Liga a camera no modo de ler a mao. Devolve o modo anterior (para voltar depois)."""
    anterior = m.camera.modo
    m.camera.modo = "mao"
    return anterior if anterior in ("olhos", "imitar", "dedos") else "olhos"


def pedra_papel_tesoura(m, t):
    import gestos
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    _braco_livre(m)
    anterior = _modo_mao(m)
    placar = {"mike": 0, "voce": 0, "empate": 0}
    m.voz.falar("Pedra, papel e tesoura! Mostra a mão para a câmera. Quando eu falar já, você joga.")
    try:
        while True:
            m.pico.mover(**gestos.mao_jogada("pedra"))
            minha = gestos.mike_escolhe()
            m.voz.falar("Pedra... papel... tesoura... já!", levantar_mic=False)
            m.pico.mover(**gestos.mao_jogada(minha))
            sua = _ler_mao(m, 1.5, gestos.jogada)
            if sua is None:
                m.voz.falar("Não vi a sua mão! Mostra ela bem na frente da câmera.")
            else:
                r = gestos.vencedor(minha, sua)
                placar[r] += 1
                m.olho.piscar(time.time())
                if r == "mike":
                    m.pico.cor("verde")
                    m.voz.falar(f"Eu joguei {minha} e você {sua}. Ganhei! " +
                                random.choice(["Sou bom nisso.", "Treinei a noite toda.", "Um olho só e mesmo assim enxerguei."]))
                elif r == "voce":
                    m.pico.cor("vermelho")
                    m.voz.falar(f"Eu joguei {minha} e você {sua}. Você ganhou! " +
                                random.choice(["Sorte de principiante.", "Quero revanche!", "Tá bom, essa foi sua."]))
                else:
                    m.pico.cor("amarelo")
                    m.voz.falar(f"Os dois jogaram {minha}. Empate!")
            if not m.voz.sim("Mais uma?"):
                break
        m.voz.falar(f"Placar final: eu {placar['mike']}, você {placar['voce']}. " +
                    ("Fui o campeão!" if placar["mike"] > placar["voce"] else
                     "Você foi melhor hoje." if placar["voce"] > placar["mike"] else "Empatamos!"))
    finally:
        m.camera.modo = anterior
        m.pico.mover(**BRACO_DESCANSO)


def copiar_dedos(m, t):
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    m.voz.falar("Mostra a mão para a câmera que eu copio os seus dedos. Para parar, fala: Mike, para.")
    m.camera.modo = "dedos"


def mostrar_numero(m, t):
    """'Mike, mostra 3 dedos' / 'conta nos dedos ate 4'."""
    import re
    import gestos
    from comandos import NUMEROS
    n = None
    for p in t.split():
        if re.fullmatch(r"\d+", p):
            n = int(p)
        elif p in NUMEROS:
            n = NUMEROS[p]
    _braco_livre(m)
    if n is None:                                   # sem numero: conta de 1 ate 4
        m.voz.falar("Contando nos dedos!", levantar_mic=False)
        for i in range(1, 5):
            m.pico.mover(**gestos.mao_numero(i))
            m.voz.falar(str(i), levantar_mic=False)
            time.sleep(0.2)
    elif n > 4:
        m.pico.mover(**gestos.mao_numero(4))
        m.voz.falar(f"Eu só tenho quatro dedos nessa mão! Mostro quatro e você imagina o resto até {n}.")
    else:
        m.pico.mover(**gestos.mao_numero(n))
        m.voz.falar(f"Olha aqui: {n}!" if n else "Zero! Mão fechada.", levantar_mic=False)
    time.sleep(1.5)
    m.pico.mover(**{k: BRACO_DESCANSO[k] for k in ("F1", "F2", "F3", "F4")})


def quantos_dedos(m, t):
    import gestos
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    anterior = _modo_mao(m)
    try:
        m.voz.falar("Mostra a mão para a câmera.")
        n = _ler_mao(m, 2.0, gestos.contar_dedos)
    finally:
        m.camera.modo = anterior
    if n is None:
        m.voz.falar("Não achei a sua mão. Chega mais perto da câmera.")
        return
    m.pico.mover(**gestos.mao_numero(min(n, 4)))
    m.voz.falar(f"Você está mostrando {n} {'dedo' if n == 1 else 'dedos'}!" + (" Eu só consigo mostrar quatro." if n > 4 else ""))
    time.sleep(1.0)
    m.pico.mover(**{k: BRACO_DESCANSO[k] for k in ("F1", "F2", "F3", "F4")})


# ====================================================================== apresentacao
def apresentacao(m, t):
    import gestos
    _braco_livre(m)
    agora = time.time
    m.pico.arcoiris()
    m.olho.piscar(agora(), 2)
    acenar(m, t, falar=False)
    m.voz.falar("Olá, pessoal! Eu sou o Mike. Um olho só, mas enxergo tudo, e muito bem.")
    m.olho.olhar(agora(), 0.15, 0.45, 2.5)
    m.voz.falar("Oi você aí desse lado!", levantar_mic=False)
    m.olho.olhar(agora(), 0.85, 0.45, 2.5)
    m.voz.falar("E você também, não pensa que eu esqueci.", levantar_mic=False)
    m.olho.olhar(agora(), 0.5, 0.45, 1.0)
    m.voz.falar("Eu sou um robô assistente. Meu olho segue o seu rosto, eu pisco sozinho "
                "e reconheço quem eu já conheço.")
    m.olho.piscar(agora())
    m.voz.falar("Eu tenho uma mão com quatro dedos. Olha só:", levantar_mic=False)
    for i in range(1, 5):
        m.pico.mover(**gestos.mao_numero(i))
        time.sleep(0.45)
    m.pico.mover(**gestos.mao_jogada("papel"))
    m.voz.falar("Eu converso com inteligência artificial que roda aqui mesmo, sem internet. "
                "Também conto piada, faço conta, cuido da agenda, jogo pedra, papel e tesoura "
                "e até imito o seu braço.")
    danca_67(m, t)
    equipe = [n for n in config.EQUIPE if n]
    if equipe:
        nomes = equipe[0] if len(equipe) == 1 else ", ".join(equipe[:-1]) + " e " + equipe[-1]
        escola = f", do {config.ESCOLA}" if config.ESCOLA else ""
        m.voz.falar(f"Eu fui feito por {nomes}{escola}. Palmas para eles!")
    else:
        m.voz.falar("Eu fui feito por estudantes muito talentosos. Palmas para eles!")
    m.pico.arcoiris()
    m.voz.falar("Para falar comigo, é só dizer Mike e o pedido. Quem quer ser o primeiro?")
    m.pico.mover(**BRACO_DESCANSO, MIC=config.MIC_BAIXO)


# ====================================================================== selfie por e-mail
def _enviar_email(para, assunto, texto, anexo=None):
    """Manda pelo Gmail do .env. Devolve (True, "") ou (False, motivo)."""
    import mimetypes
    import smtplib
    import ssl
    from email.message import EmailMessage
    usuario, senha = os.environ.get("EMAIL_USUARIO"), os.environ.get("EMAIL_SENHA")
    if not usuario or not senha:
        return False, "sem EMAIL_USUARIO/EMAIL_SENHA no .env"
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = usuario, para, assunto
    msg.set_content(texto)
    if anexo:
        tipo = (mimetypes.guess_type(anexo)[0] or "application/octet-stream").split("/")
        with open(anexo, "rb") as f:
            msg.add_attachment(f.read(), maintype=tipo[0], subtype=tipo[1], filename=os.path.basename(anexo))
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=20) as s:
            s.login(usuario, senha)
            s.send_message(msg)
        return True, ""
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def _moldura(img_bgr):
    """Foto espelhada (como selfie) com borda verde e 'Eu e o Mike!' embaixo."""
    import cv2
    from PIL import Image, ImageDraw
    import legenda
    img = Image.fromarray(cv2.cvtColor(cv2.flip(img_bgr, 1), cv2.COLOR_BGR2RGB))
    b, faixa = 24, 90
    w, h = img.size
    nova = Image.new("RGB", (w + 2 * b, h + 2 * b + faixa), legenda.VERDE)
    nova.paste(img, (b, b))
    d = ImageDraw.Draw(nova)
    d.text((b + 10, h + b + 12), "Eu e o Mike!", font=legenda._fonte(48, True), fill=(255, 255, 255))
    d.text((w - 170, h + b + 30), datetime.now().strftime("%d/%m/%Y"), font=legenda._fonte(30), fill=(255, 255, 255))
    return nova


def _pedir_email(foto, segundos=90):
    """Janela com a foto e um campo para digitar o e-mail. Devolve o e-mail ou None."""
    import tkinter as tk
    from PIL import Image, ImageTk
    root = tk.Tk()
    root.title("Foto com o Mike")
    root.attributes("-topmost", True)
    img = Image.open(foto)
    img.thumbnail((640, 520))
    ph = ImageTk.PhotoImage(img, master=root)
    tk.Label(root, image=ph).pack(padx=10, pady=10)
    tk.Label(root, text="Quer a foto? Digite seu e-mail e aperte Enter:", font=("Segoe UI", 16)).pack()
    var = tk.StringVar()
    campo = tk.Entry(root, textvariable=var, font=("Segoe UI", 20), width=30)
    campo.pack(padx=10, pady=8)
    res = {"email": None}

    def enviar(*_):
        res["email"] = var.get().strip()
        root.destroy()

    botoes = tk.Frame(root)
    botoes.pack(pady=8)
    tk.Button(botoes, text="Enviar", font=("Segoe UI", 14), command=enviar).pack(side="left", padx=8)
    tk.Button(botoes, text="Não, obrigado", font=("Segoe UI", 14), command=root.destroy).pack(side="left", padx=8)
    root.bind("<Return>", enviar)
    root.bind("<Escape>", lambda *_: root.destroy())
    root.after(segundos * 1000, root.destroy)
    root.after(200, campo.focus_force)
    root.mainloop()
    return res["email"]


def selfie(m, t):
    import re
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    os.makedirs(config.PASTA_FOTOS, exist_ok=True)
    m.voz.falar("Foto! Chega pertinho e faz pose.")
    m.olho.olhar(time.time(), 0.5, 0.5, 4)
    for n in ("Três", "dois", "um"):
        m.voz.falar(n, levantar_mic=False)
    m.pico.cor("branco")
    img = m.camera.quadro()
    m.olho.piscar(time.time())
    if img is None:
        m.voz.falar("Ops, a câmera não tirou a foto.")
        return
    foto = os.path.join(config.PASTA_FOTOS, datetime.now().strftime("foto_%Y%m%d_%H%M%S.jpg"))
    _moldura(img).save(foto, quality=92)
    print("[foto] salva em", foto)
    m.voz.falar("Ficou ótima! Se quiser receber, digita o seu e-mail no computador.", levantar_mic=False)
    email = _pedir_email(foto)
    if not email:
        m.voz.falar("Tudo bem, a foto fica guardada comigo.")
        return
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        m.voz.falar("Esse e-mail parece errado. Tenta de novo com: Mike, tira uma foto.")
        return
    m.pico.cor("amarelo")
    m.voz.falar("Enviando...", levantar_mic=False)
    ok, erro = _enviar_email(email, "Sua foto com o Mike!",
                             "Oi! Aqui está a sua foto com o Mike.\nObrigado por visitar a gente!\n\n-- Mike", foto)
    if ok:
        m.pico.arcoiris()
        m.voz.falar("Pronto, mandei! Olha a sua caixa de entrada, e o spam também.")
    else:
        print("[email] erro:", erro)
        m.pico.cor("vermelho")
        m.voz.falar("Meu correio está com problema agora, mas a foto ficou guardada aqui.")


# ====================================================================== pessoas e tempo
def quantas_pessoas(m, t):
    if not m.camera:
        m.voz.falar("Estou sem câmera agora.")
        return
    n, fim = 0, time.time() + 1.5
    m.olho.olhar(time.time(), 0.5, 0.45, 1.5)
    while time.time() < fim:
        n = max(n, m.camera.pessoas())
        time.sleep(0.1)
    if n == 0:
        m.voz.falar("Não estou vendo ninguém. Vocês são fantasmas?")
    elif n == 1:
        m.voz.falar("Só tem você aqui. Mas tudo bem, você vale por dez.")
    else:
        m.voz.falar(f"Estou vendo {n} pessoas! " + ("Uma plateia! Que chique." if n >= 4 else "Oi, galera!"))


def _fim_lembrete(m, item):
    if item not in m.lembretes:
        return                                    # foi cancelado
    m.lembretes.remove(item)
    with m.acao:
        m.pico.arcoiris()
        m.olho.piscar(time.time(), 3)
        m.voz.falar(f"Ei! {item['texto']}" if item["texto"] else f"Ei! Passou o tempo: {item['falado']}!")


def _falar_tempo(seg):
    seg = int(round(seg))
    h, r = divmod(seg, 3600)
    mi, s = divmod(r, 60)
    partes = []
    if h:
        partes.append(f"{h} {'hora' if h == 1 else 'horas'}")
    if mi:
        partes.append(f"{mi} {'minuto' if mi == 1 else 'minutos'}")
    if s and not h:
        partes.append(f"{s} {'segundo' if s == 1 else 'segundos'}")
    return " e ".join(partes) or "0 segundos"


def lembrete(m, t):
    import threading
    from comandos import tempo_em_segundos
    seg = tempo_em_segundos(t)
    if not seg:
        seg = tempo_em_segundos(m.voz.perguntar("Daqui a quanto tempo? Fala tipo: 5 minutos."))
    if not seg:
        m.voz.falar("Não entendi o tempo. Fala tipo: Mike, me avisa em 5 minutos.")
        return
    o_que = depois_de(t, ["me lembra de", "me lembre de", "lembra de", "lembre de", "me avisa para", "me avisa de"])
    for corte in (" em ", " daqui a ", " daqui "):
        if corte in f" {o_que} ":
            o_que = f" {o_que} ".split(corte)[0].strip()
    item = {"fim": time.time() + seg, "texto": o_que, "falado": _falar_tempo(seg)}
    if not hasattr(m, "lembretes"):
        m.lembretes = []
    m.lembretes.append(item)
    tm = threading.Timer(seg, _fim_lembrete, args=(m, item))
    tm.daemon = True
    tm.start()
    m.voz.falar(f"Combinado! Daqui a {item['falado']} eu te aviso" + (f" de {o_que}." if o_que else "."))


def quanto_falta(m, t):
    itens = sorted(getattr(m, "lembretes", []), key=lambda i: i["fim"])
    if not itens:
        m.voz.falar("Não tem nenhum cronômetro ligado.")
        return
    m.voz.falar(f"Faltam {_falar_tempo(itens[0]['fim'] - time.time())}.")


def cancelar_lembretes(m, t):
    n = len(getattr(m, "lembretes", []))
    m.lembretes = []
    m.voz.falar("Cancelei." if n else "Não tinha nenhum cronômetro.")


# ====================================================================== jogos
def duelo(m, t):
    import jogos
    jogos.duelo_de_olhar(m, t)


def adivinha(m, t):
    import jogos
    jogos.adivinha_numero(m, t)


def mandou(m, t):
    import jogos
    jogos.mike_mandou(m, t)


def jogos_lista(m, t):
    m.voz.falar("Eu sei jogar pedra, papel e tesoura, duelo de olhar, adivinha o número, Mike mandou "
                "e jogo da velha. Fala Mike e o nome do jogo!")


# ====================================================================== APIs da internet (sem chave)
ARTIGOS = ("um ", "uma ", "o ", "a ", "os ", "as ", "sobre ")


def _limpar_termo(termo):
    termo = (termo or "").strip(" ?")
    mudou = True
    while mudou:
        mudou = False
        for a in ARTIGOS:
            if termo.startswith(a):
                termo, mudou = termo[len(a):], True
    return termo.strip()


def wikipedia(m, t):
    import apis
    termo = _limpar_termo(depois_de(t, ["pesquisa na wikipedia", "procura na wikipedia", "wikipedia",
                                        "me fala sobre", "me conta sobre", "o que e", "o que sao", "quem foi",
                                        "quem inventou"]))
    if "quem inventou" in t and termo:
        termo = "invenção " + termo
    if not termo:
        termo = _limpar_termo(m.voz.perguntar("Sobre o que você quer saber?"))
    if not termo:
        return
    m.olho.olhar(time.time(), 0.7, 0.25, 1.5)
    m.pico.cor("roxo")
    resumo = apis.wikipedia(termo)
    if resumo:
        m.voz.falar(resumo)
    else:
        conversar(m, t)                       # sem internet ou nada achado: a IA responde


def dolar(m, t):
    import apis
    c = apis.moedas()
    if not c:
        m.voz.falar("Sem internet eu não consigo ver o dólar agora.")
        return
    if "euro" in t:
        m.voz.falar(f"O euro está {apis.reais_falado(c['euro'])}.")
    elif "bitcoin" in t:
        m.voz.falar(f"Um bitcoin está valendo uns {int(c['bitcoin']):,} reais. Mais caro que eu!".replace(",", "."))
    else:
        m.voz.falar(f"O dólar está {apis.reais_falado(c['dolar'])}, e o euro {apis.reais_falado(c['euro'])}.")


def hoje_na_historia(m, t):
    import apis
    r = apis.hoje_na_historia()
    if not r:
        m.voz.falar("Sem internet, a minha máquina do tempo não funciona.")
        return
    ano, texto = r
    m.voz.falar(f"Num dia como hoje, em {ano}: {texto}")


def estacao_espacial(m, t):
    import apis
    r = apis.estacao_espacial()
    if not r:
        m.voz.falar("Perdi o sinal da estação espacial. Sem internet não dá para ver.")
        return
    m.olho.olhar(time.time(), 0.5, 0.05, 2.5)              # olha para o ceu
    onde = f"em cima de {r['lugar']}" if r["lugar"] else "em algum lugar no meio do caminho"
    vel = f"{r['velocidade']:,.0f}".replace(",", ".")
    oceano = r["lugar"].lower().startswith("oceano")
    onde = (f"em cima do {r['lugar']}" if oceano else onde)
    m.voz.falar(f"A Estação Espacial Internacional está agora {onde}, a {r['altitude']:.0f} quilômetros de altura, "
                f"voando a {vel} quilômetros por hora!")


def traduzir(m, t):
    from ia import IAIndisponivel
    m.olho.olhar(time.time(), 0.7, 0.25, 1.0)
    m.pico.cor("roxo")
    try:
        r = m.ia.tarefa("Voce e um tradutor. Responda SO com a traducao pedida, curta, sem explicar. "
                        "Se pedirem como se diz algo em outra lingua, de a frase traduzida.", t)
    except IAIndisponivel:
        m.voz.falar("Minha inteligência está dormindo. Abre o Ollama no computador.")
        return
    m.voz.falar(r or "Essa eu não sei traduzir.")


# ====================================================================== IA
def conversar(m, t):
    from ia import IAIndisponivel
    pergunta = t
    m.olho.olhar(time.time(), 0.7, 0.25, 1.0)                 # olhar "pensando"
    m.pico.cor("roxo")
    import itertools
    try:
        frases = m.ia.perguntar_em_frases(pergunta)
        primeira = next(frases, None)                 # espera so a primeira frase, nao a resposta toda
    except IAIndisponivel as e:
        print("[ia]", e)
        m.voz.falar("Minha inteligência está dormindo. Abre o Ollama no computador.")
        return
    except Exception as e:
        print("[ia] erro:", e)
        m.voz.falar("Deu um nó no meu cérebro. Pergunta de novo?")
        return
    if primeira is None:
        m.voz.falar("Fiquei sem palavras. Isso é raro.")
        return
    m.voz.falar(itertools.chain([primeira], frases))


def esquecer_conversa(m, t):
    m.ia.esquecer()
    m.voz.falar("Pronto, esqueci a nossa conversa. Quem é você mesmo?")


# ====================================================================== tabela de comandos
COMANDOS = [
    Comando("tchau", tchau, ["desligar", "desliga", "ate mais", "tchau mike", "tchau programa", "desliga o programa",
                                  "fecha o programa", "fechar programa"], exatos=["tchau", "adeus", "sair"]),
    Comando("parar", parar, ["para de imitar", "chega de imitar", "pode parar", "parar de imitar"],
            exatos=["para", "parar", "chega", "pare"]),
    Comando("imitar", imitar, ["me imita", "imita", "imitar", "me copia", "copia meu braco", "modo imitacao"]),
    Comando("oi", oi, ["oi", "ola", "e ai", "bom dia", "boa tarde", "boa noite"]),
    Comando("quem e voce", quem_e_voce, ["quem e voce", "qual seu nome", "qual o seu nome"]),
    Comando("apresentacao", apresentacao, ["se apresenta", "se apresente", "apresente se", "apresentacao",
                                           "modo apresentacao", "apresenta pra galera", "fala com o publico"]),
    Comando("ajuda", ajuda, ["o que voce sabe fazer", "o que voce faz", "ajuda", "comandos"]),
    Comando("hora", hora, ["que horas sao", "que hora e", "horas", "hora"]),
    Comando("data", data, ["que dia e hoje", "que dia hoje", "qual a data", "data de hoje", "que dia e"]),
    Comando("conta", conta, ["quanto e", "quanto da", "calcula", "matematica", "conta de", "faz uma conta"]),
    Comando("piada", piada, ["piada", "piadas", "algo engracado", "me faz rir"]),
    Comando("sorte", sorte, ["sorte", "minha sorte", "biscoito da sorte", "frase do dia", "fortuna"]),
    Comando("jogo da velha", jogo_da_velha, ["jogo da velha", "jogar", "vamos jogar", "jogo"]),
    Comando("agenda anotar", agenda_anotar, ["anota na agenda", "adiciona na agenda", "coloca na agenda", "anota", "lembrete"]),
    Comando("agenda ler", agenda_ler, ["le a agenda", "ler a agenda", "ler agenda", "minha agenda", "ver agenda",
                                       "o que tem na agenda", "compromissos"]),
    Comando("agenda limpar", agenda_limpar, ["limpa a agenda", "limpar agenda", "apaga a agenda", "limpar a agenda"]),
    Comando("clima", clima, ["clima", "previsao do tempo", "como esta o tempo", "vai chover", "temperatura"]),
    Comando("pesquisar", pesquisar, ["pesquisa", "pesquisar", "procura", "procurar", "google"]),
    Comando("formula 1", formula1, ["formula 1", "formula um", "f1"]),
    Comando("email", email, ["manda um email", "mandar email", "enviar email", "email", "e mail", "correio"]),
    Comando("ler texto", ler_texto, ["le esse texto", "ler texto", "le isso", "le pra mim", "o que esta escrito"]),
    Comando("aprender rosto", aprender_rosto, ["aprende meu rosto", "aprenda meu rosto", "aprender rosto",
                                               "grava meu rosto", "meu nome e"]),
    Comando("quem sou eu", quem_sou_eu, ["quem sou eu", "voce me conhece", "sabe quem eu sou", "reconhece"]),
    Comando("levantar", levantar_bracos, ["levanta os bracos", "levantar braco", "levanta o braco", "bracos para cima",
                                          "maos para cima", "levanta"]),
    Comando("abaixar", abaixar_bracos, ["abaixa os bracos", "abaixar braco", "abaixa o braco", "bracos para baixo", "abaixa"]),
    Comando("acenar", acenar, ["acena", "acenar", "da tchau", "da oi", "manda um tchau"]),
    Comando("piscar", piscadinha, ["pisca", "piscadinha", "piscar", "pisca pra mim"]),
    Comando("67", danca_67, ["67", "6 7", "seis sete", "dança", "danca", "dancar"]),
    Comando("dormir", dormir, ["dorme", "dormir", "vai dormir", "descansa", "modo soneca"]),
    Comando("papagaio", papagaio, ["repete", "repita", "papagaio"]),
    Comando("pedra papel tesoura", pedra_papel_tesoura, ["pedra papel e tesoura", "pedra papel tesoura", "jokenpo",
                                                         "joquempo", "jo ken po", "pedra papel", "jogar jokenpo"]),
    Comando("copiar dedos", copiar_dedos, ["copia meus dedos", "copia os meus dedos", "imita minha mao",
                                           "imita a minha mao", "copia minha mao", "imita meus dedos"]),
    Comando("quantos dedos", quantos_dedos, ["quantos dedos", "conta meus dedos", "quantos dedos eu tenho"]),
    Comando("mostrar numero", mostrar_numero, ["dedos", "conta nos dedos", "mostra nos dedos", "conta ate"]),
    Comando("selfie", selfie, ["tira uma foto", "tirar uma foto", "tira foto", "selfie", "foto comigo", "uma foto"]),
    Comando("quantas pessoas", quantas_pessoas, ["quantas pessoas", "quanta gente", "quantos somos",
                                                 "quantas pessoas tem aqui", "quantos estao aqui"]),
    Comando("lembrete", lembrete, ["me avisa em", "me avisa daqui", "me lembra de", "me lembre de", "cronometro",
                                   "timer", "temporizador", "me avisa"]),
    Comando("quanto falta", quanto_falta, ["quanto tempo falta", "quanto falta", "tempo restante"]),
    Comando("cancelar lembrete", cancelar_lembretes, ["cancela o cronometro", "cancela o lembrete", "cancela o timer",
                                                       "para o cronometro", "cancelar cronometro"]),
    Comando("duelo de olhar", duelo, ["duelo de olhar", "quem pisca primeiro", "duelo", "concurso de olhar",
                                      "jogo do olhar", "nao pisca"]),
    Comando("adivinha o numero", adivinha, ["adivinha o numero", "adivinhar o numero", "adivinha um numero",
                                            "pensa num numero", "jogo do numero"]),
    Comando("mike mandou", mandou, ["mike mandou", "maike mandou", "seu mestre mandou", "o mestre mandou",
                                    "simon diz", "mandou"]),
    Comando("jogos", jogos_lista, ["que jogos", "quais jogos", "vamos brincar", "brincar", "jogos"]),
    Comando("wikipedia", wikipedia, ["pesquisa na wikipedia", "procura na wikipedia", "wikipedia", "me fala sobre",
                                     "me conta sobre", "o que e", "o que sao", "quem foi", "quem inventou"]),
    Comando("dolar", dolar, ["dolar", "cotacao", "euro", "bitcoin", "quanto ta o dolar"]),
    Comando("hoje na historia", hoje_na_historia, ["hoje na historia", "aconteceu hoje", "num dia como hoje",
                                                   "fato historico", "curiosidade historica"]),
    Comando("estacao espacial", estacao_espacial, ["estacao espacial", "onde esta a estacao", "iss"]),
    Comando("traduzir", traduzir, ["como se diz", "como fala", "traduz", "traduzir", "traducao", "em ingles",
                                   "em espanhol"]),
    Comando("esquecer", esquecer_conversa, ["esquece a conversa", "esquece tudo", "nova conversa"]),
]
