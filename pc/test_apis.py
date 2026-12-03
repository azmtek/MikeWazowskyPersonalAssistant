import apis
from comandos import escolher
from habilidades import COMANDOS, _limpar_termo


def test_resumir_e_reais():
    assert apis.resumir("Primeira frase (pronuncia). Segunda frase! Terceira.") == "Primeira frase. Segunda frase!"
    assert apis.reais_falado(5.5895) == "5 reais e 59 centavos"
    assert apis.reais_falado(1.0) == "1 real"
    assert apis.descrever_tempo(61) == "chuva fraca"


def test_comandos_das_apis():
    casos = {"o que e um buraco negro": "wikipedia", "quem foi santos dumont": "wikipedia",
             "quanto ta o dolar": "dolar", "aconteceu hoje na historia": "hoje na historia",
             "onde esta a estacao espacial": "estacao espacial", "como se diz obrigado em ingles": "traduzir",
             "quanto e 12 vezes 7": "conta", "quem e voce": "quem e voce", "pesquisa robos fofos": "pesquisar"}
    for frase, nome in casos.items():
        assert escolher(frase, COMANDOS).nome == nome, frase
    assert _limpar_termo("um buraco negro?") == "buraco negro"


def test_hoje_na_historia_sem_tragedia():
    assert apis._triste("Atentado de San Bernardino: atiradores matam 14 pessoas")
    assert apis._triste("Começa a Segunda Guerra Mundial")
    assert not apis._triste("O ônibus espacial Columbia é lançado na missão STS-35")
