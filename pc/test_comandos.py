import pytest

from comandos import calcular, depois_de, escolher, normalizar, numero_falado, tirar_ativacao
from habilidades import COMANDOS
import config


def nome(texto):
    c = escolher(texto, COMANDOS)
    return c.nome if c else None


def test_normalizar():
    assert normalizar("Mike, QUE horas são?") == "mike que horas sao"
    assert normalizar("2,5 vezes 3") == "2,5 vezes 3"


@pytest.mark.parametrize("frase,ativou,resto", [
    ("Mike, que horas são?", True, "que horas sao"),
    ("ok maike conta uma piada", True, "conta uma piada"),
    ("Mike", True, ""),
    ("que horas são", False, "que horas sao"),
])
def test_ativacao(frase, ativou, resto):
    assert tirar_ativacao(frase, config.PALAVRAS_DE_ATIVACAO) == (ativou, resto)


@pytest.mark.parametrize("frase,esperado", [
    ("que horas são", "hora"),
    ("que dia é hoje", "data"),
    ("conta uma piada", "piada"),
    ("me imita", "imitar"),
    ("para", "parar"),
    ("para de imitar", "parar"),
    ("anota na agenda comprar servo", "agenda anotar"),
    ("lê a agenda", "agenda ler"),
    ("limpa a agenda", "agenda limpar"),
    ("como está o tempo no Rio", "clima"),
    ("pesquisa gatos fofos", "pesquisar"),
    ("vamos jogar jogo da velha", "jogo da velha"),
    ("aprende meu rosto", "aprender rosto"),
    ("quem sou eu", "quem sou eu"),
    ("seis sete", "67"),
    ("que oras sao", "hora"),                      # erro de reconhecimento
    ("por que o céu é azul", None),                # vai para a IA
    ("me fala mais sobre dinossauros", None),      # "mais" nao pode virar conta
    ("abre o google para mim", "pesquisar"),       # "para" no meio da frase nao e "parar"
])
def test_escolher(frase, esperado):
    assert nome(frase) == esperado


@pytest.mark.parametrize("frase,valor", [
    ("quanto é 12 vezes 3", 36), ("7 + 8", 15), ("10 dividido por 4", 2.5), ("dois elevado a 10", 1024),
    ("quanto é 2,5 mais 1", 3.5), ("9 menos 12", -3), ("5x5", 25), ("1 dividido por 0", None),
    ("me fala mais sobre dinossauros", None),
])
def test_calcular(frase, valor):
    assert calcular(frase) == valor


def test_depois_de_e_numero():
    assert depois_de("pesquisa sobre gatos fofos", ["pesquisa", "pesquisa sobre"]) == "gatos fofos"
    assert depois_de("clima em sao paulo", ["em", "no"]) == "sao paulo"
    assert numero_falado(36.0) == "36" and numero_falado(2.5) == "2,5"


def test_comandos_novos():
    from habilidades import COMANDOS
    casos = {
        "vamos jogar pedra papel e tesoura": "pedra papel tesoura",
        "jogar jokenpo": "pedra papel tesoura",
        "copia meus dedos": "copiar dedos",
        "quantos dedos eu tenho": "quantos dedos",
        "mostra 3 dedos": "mostrar numero",
        "conta nos dedos": "mostrar numero",
        "se apresenta": "apresentacao",
        "quem e voce": "quem e voce",
        "jogo da velha": "jogo da velha",
    }
    for frase, nome in casos.items():
        assert escolher(frase, COMANDOS).nome == nome, frase


def test_vosk_mike():
    from voz import consertar_mike_vosk
    assert consertar_mike_vosk("mas que conta uma piada") == "mike conta uma piada"
    assert consertar_mike_vosk("que que horas sao") == "mike que horas sao"
    assert consertar_mike_vosk("que se apresenta") == "mike se apresenta"
    assert consertar_mike_vosk("ola pessoal") == "ola pessoal"
    assert tirar_ativacao(consertar_mike_vosk("que para"), config.PALAVRAS_DE_ATIVACAO) == (True, "para")


def test_tempo_em_segundos():
    from comandos import tempo_em_segundos
    assert tempo_em_segundos("me avisa em 5 minutos") == 300
    assert tempo_em_segundos("cronometro de 30 segundos") == 30
    assert tempo_em_segundos("me lembra de beber agua em vinte e cinco minutos") == 1500
    assert tempo_em_segundos("meia hora") == 1800
    assert tempo_em_segundos("dois minutos e meio") == 150
    assert tempo_em_segundos("1 hora e 10 minutos") == 4200
    assert tempo_em_segundos("me avisa depois") is None


def test_comandos_do_evento():
    casos = {"tira uma foto": "selfie", "quantas pessoas tem aqui": "quantas pessoas",
             "me avisa em 5 minutos": "lembrete", "quanto tempo falta": "quanto falta",
             "duelo de olhar": "duelo de olhar", "adivinha o numero": "adivinha o numero",
             "mandou": "mike mandou", "mike mandou": "mike mandou", "que jogos voce tem": "jogos",
             "cancela o cronometro": "cancelar lembrete"}
    for frase, nome in casos.items():
        assert escolher(frase, COMANDOS).nome == nome, frase
