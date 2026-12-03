"""Configuracoes do Mike. Mude aqui o que for preciso (porta, camera, voz, IA...).

Senhas e chaves NAO ficam aqui: ficam no arquivo .env (copie .env.exemplo para .env).
Os limites dos servos do olho ficam em calibracao.json (gerado pelo calibrar.py).
"""
import json
import os

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_DADOS = os.path.join(PASTA, "dados")
os.makedirs(PASTA_DADOS, exist_ok=True)

# ---------------------------------------------------------------- conexao
PORTA_PICO = None          # None = acha o Pico sozinho. Ou ex.: "COM5"
CAMERA = 0                 # 0 = primeira webcam
MOSTRAR_JANELA = True      # janela com a imagem da camera

# ---------------------------------------------------------------- voz
NOME = "mike"
# como o reconhecimento de voz costuma escrever "Mike"
PALAVRAS_DE_ATIVACAO = ["mike", "maike", "maik", "mique", "maiki", "maique"]
RECONHECIMENTO = "google"  # "google" (precisa de internet) ou "vosk" (offline, precisa do modelo)
PASTA_MODELO_VOSK = os.path.join(PASTA, "modelos", "vosk-model-small-pt-0.3")
FALA = "gtts"              # "gtts" (voz do Google, precisa de internet) ou "pyttsx3" (offline)
IDIOMA = "pt"
SEGUNDOS_ESPERANDO_FALA = 6

# ---------------------------------------------------------------- IA local (Ollama)
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"   # 127.0.0.1: no Windows o "localhost" atrasa 2 s
OLLAMA_MANTER = "2h"          # deixa a IA carregada (senao, depois de 5 min parado, a 1a resposta demora)
OLLAMA_MODELO = "llama3.2:3b"   # leve e roda sem internet. Troque por "llama3" se o PC aguentar
PERSONALIDADE = (
    "Voce e o Mike, um monstrinho verde de um olho so, baixinho, engracado, um pouco convencido "
    "e muito simpatico. Voce e um robo de mesa feito por estudantes. Responda SEMPRE em portugues "
    "do Brasil, em no maximo 3 frases curtas, porque sua resposta vai ser falada em voz alta. "
    "Nao use emojis, listas nem asteriscos."
)

# ---------------------------------------------------------------- outras habilidades
CIDADE_PADRAO = "Sao Paulo"

# ---------------------------------------------------------------- olho
# Valores padrao. O calibrar.py grava os valores reais em calibracao.json, que tem prioridade.
OLHO = {
    "OX": {"min": 50, "centro": 90, "max": 130, "inverter": False},
    "OY": {"min": 60, "centro": 90, "max": 120, "inverter": False},
    "PAL": {"aberta": 40, "fechada": 120},
}
OLHO_SEGUE_ROSTO = True
PISCAR_A_CADA = (2.5, 6.0)      # segundos (sorteado entre os dois)

# ---------------------------------------------------------------- reacoes sozinho (comportamento.py)
ACENAR_PARA_CONHECIDOS = True   # reconhece um rosto aprendido -> acena e fala "Oi, <nome>!"
CUMPRIMENTAR_DE_NOVO_APOS = 600 # s: nao cumprimenta a mesma pessoa de novo antes disso
REAGIR_AO_SORRISO = True        # voce sorri -> ele pisca e comenta
SORRISO_INTERVALO = 45          # s entre um comentario de sorriso e outro
COCHILAR_APOS = 90              # s sem ver ninguem -> cochila (0 = nunca)

# ---------------------------------------------------------------- dia da apresentacao (sem baba)
MODO_EVENTO = True              # "Mike, tchau" so se despede (nao fecha o programa). Fechar: q na janela ou Ctrl+C
CONVERSA_CONTINUA_SEGUNDOS = 8  # depois de conversar, ouve a proxima frase sem precisar falar "Mike" (0 = desliga)
CONVIDAR_VISITANTES = True      # alguem novo chega -> ele chama para brincar
ANIMAR_SE_PARADO = 120          # s com gente na frente e ninguem pedindo nada -> ele puxa assunto (0 = nunca)
ESQUECER_CONVERSA_APOS = 45     # s sem ninguem na frente -> esquece a conversa (o proximo visitante e outra pessoa)
ACORDAR_SOZINHO_APOS = 180      # s dormindo ("Mike, dorme") com gente na frente -> acorda sozinho (0 = nunca)
LEGENDA_GRANDE = False          # janela com legenda grande (ou rode com --legenda)
PASTA_FOTOS = os.path.join(PASTA_DADOS, "fotos")

# ---------------------------------------------------------------- apresentacao ("Mike, se apresenta")
# Nomes da equipe que o Mike fala no fim da apresentacao, ex.: ["Maria", "Joao", "Ana"]
EQUIPE = []
ESCOLA = ""                     # ex.: "Colegio Tal" (vazio = nao fala)

# ---------------------------------------------------------------- braco do microfone
MIC_BAIXO = 0
MIC_CIMA = 100

ARQ_CALIBRACAO = os.path.join(PASTA, "calibracao.json")


def carregar_calibracao():
    if os.path.exists(ARQ_CALIBRACAO):
        with open(ARQ_CALIBRACAO, encoding="utf-8") as f:
            dados = json.load(f)
        for k, v in dados.items():
            if k in OLHO:
                OLHO[k].update(v)


def salvar_calibracao():
    with open(ARQ_CALIBRACAO, "w", encoding="utf-8") as f:
        json.dump(OLHO, f, indent=2)


def ler_env():
    """Le o arquivo .env (linhas CHAVE=valor) para dentro de os.environ."""
    arq = os.path.join(PASTA, ".env")
    if not os.path.exists(arq):
        return
    with open(arq, encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            k, v = linha.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


carregar_calibracao()
ler_env()

# ---------------------------------------------------------------- hardware extra (opcional)
# Botao de falar (GP14 da Pico) e sensor de toque (GP15): veja o firmware/main.py.
BOTAO_OUVE_SEGUNDOS = 10     # depois de apertar o botao, ouve a proxima frase sem precisar dizer "Mike"
MICROFONE = None             # parte do nome do microfone, ex. "USB" ou "Lapela". None = o padrao do Windows
PAUSA_FIM_DA_FRASE = 0.6     # segundos de silencio que encerram a sua frase (0,8 = padrao; menor = responde mais rapido)
