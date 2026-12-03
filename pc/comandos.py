"""Entender o que foi dito: palavra de ativacao ("Mike, ...") e qual comando executar.

Nao depende de nada externo (da para testar com pytest).
"""
import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple


def normalizar(texto):
    """'Mike, QUE horas são?' -> 'mike que horas sao'"""
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9+\-*/x., ]", " ", t)
    t = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", t)       # tira pontuacao, mas mantem 2,5 e 3.1
    return re.sub(r"\s+", " ", t).strip()


def tirar_ativacao(texto, palavras) -> Tuple[bool, str]:
    """Procura a palavra de ativacao. Devolve (achou, resto da frase depois dela)."""
    n = normalizar(texto).split()
    for i, p in enumerate(n):
        if p in palavras:
            return True, " ".join(n[i + 1:])
    return False, normalizar(texto)


@dataclass
class Comando:
    nome: str
    funcao: Callable
    gatilhos: List[str]
    exatos: List[str] = field(default_factory=list)   # so valem se a frase for exatamente isso


def escolher(texto, comandos, corte=0.8) -> Optional[Comando]:
    """Escolhe o comando. Regras, em ordem:
    1. frase igual a um gatilho exato
    2. frase contem um gatilho (palavras inteiras); o gatilho mais comprido ganha
    3. frase parecida com um gatilho (erro de reconhecimento de voz)"""
    t = normalizar(texto)
    if not t:
        return None
    for c in comandos:
        if t in [normalizar(g) for g in c.exatos]:
            return c
    melhor, tam = None, 0
    tt = f" {t} "
    for c in comandos:
        for g in c.gatilhos:
            g = normalizar(g)
            if f" {g} " in tt and len(g) > tam:
                melhor, tam = c, len(g)
    if melhor:
        return melhor
    melhor, nota = None, corte
    for c in comandos:
        for g in c.gatilhos + c.exatos:
            r = difflib.SequenceMatcher(None, t, normalizar(g)).ratio()
            if r >= nota:
                melhor, nota = c, r
    return melhor


def depois_de(texto, gatilhos):
    """Texto que vem depois do gatilho. depois_de('pesquisa gatos fofos', ['pesquisa']) -> 'gatos fofos'"""
    t = normalizar(texto)
    for g in sorted((normalizar(g) for g in gatilhos), key=len, reverse=True):
        m = re.search(rf"(?:^| ){re.escape(g)}(?: |$)(.*)", t)
        if m:
            return m.group(1).strip()
    return ""


# ---------------------------------------------------------------- contas
NUMEROS = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13,
    "catorze": 14, "quatorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18,
    "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "cem": 100, "mil": 1000,
}
OPERADORES = [
    ("elevado a", "**"), ("elevado ao", "**"), ("dividido por", "/"), ("divido por", "/"),
    ("dividido", "/"), ("multiplicado por", "*"), ("vezes", "*"), ("x", "*"), ("*", "*"),
    ("mais", "+"), ("+", "+"), ("menos", "-"), ("-", "-"), ("/", "/"),
]


def calcular(texto):
    """'quanto e 12 vezes 3' -> 36.0 ; 'raiz' ou frase sem conta -> None. So 2 numeros e 1 operacao."""
    t = normalizar(texto).replace(",", ".")
    t = re.sub(r"(\d)([+\-*/x])(\d)", r"\1 \2 \3", t)
    for nome, op in sorted(OPERADORES, key=lambda o: -len(o[0])):
        m = re.search(rf"(\S+) {re.escape(nome)} (\S+)", t)
        if not m:
            continue
        a, b = _numero(m.group(1)), _numero(m.group(2))
        if a is None or b is None:
            continue
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return None if b == 0 else a / b
        if op == "**":
            return a ** b if abs(b) <= 100 else None
    return None


def _numero(p):
    try:
        return float(p)
    except ValueError:
        return float(NUMEROS[p]) if p in NUMEROS else None


def numero_falado(v):
    """36.0 -> '36' ; 2.5 -> '2,5'"""
    if v == int(v):
        return str(int(v))
    return f"{v:.2f}".rstrip("0").replace(".", ",")


# ---------------------------------------------------------------- tempo (cronometro / lembrete)
UNIDADES = {"segundo": 1, "segundos": 1, "minuto": 60, "minutos": 60, "min": 60, "hora": 3600, "horas": 3600}


def tempo_em_segundos(texto):
    """'me avisa em 5 minutos' -> 300 ; 'meia hora' -> 1800 ; 'dois minutos e meio' -> 150 ; sem tempo -> None"""
    t = normalizar(texto)
    if "meia hora" in t:
        return 1800
    palavras = t.split()
    total, achou = 0, False
    for i, p in enumerate(palavras):
        if p not in UNIDADES:
            continue
        # junta o numero que vem antes da unidade: "25", "vinte e cinco", "um"
        n, j = 0, i - 1
        partes = []
        while j >= 0 and (palavras[j] in NUMEROS or palavras[j] == "e" or palavras[j].isdigit()):
            partes.insert(0, palavras[j])
            j -= 1
        while partes and partes[0] == "e":
            partes.pop(0)
        for q in partes:
            if q.isdigit():
                n += int(q)
            elif q in NUMEROS:
                n += NUMEROS[q]
        if not partes:
            n = 1                                    # "um minuto" sem numero escrito -> "minuto"
        total += n * UNIDADES[p]
        achou = True
        if i + 2 < len(palavras) + 1 and palavras[i + 1:i + 3] == ["e", "meio"]:
            total += UNIDADES[p] // 2
    return total if achou else None
