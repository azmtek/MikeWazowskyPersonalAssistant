from ia import _fim_de_frase
from voz import frases_de


def test_frases_de():
    assert frases_de("Oi! Tudo bem com você? Eu sou o Mike.") == ["Oi! Tudo bem com você?", "Eu sou o Mike."]
    assert frases_de("") == []


def test_fim_de_frase_no_streaming():
    assert _fim_de_frase("Oi! Eu sou o Mike") is None           # "Oi!" e curto, a frase seguinte nao acabou
    b = "Oi! Eu sou o Mike, um robô. E vo"
    assert b[:_fim_de_frase(b)] == "Oi! Eu sou o Mike, um robô. "
