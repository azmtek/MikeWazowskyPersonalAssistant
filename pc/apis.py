"""APIs gratis da internet, sem chave (se a internet cair, cada funcao devolve None e o Mike se vira).

    wikipedia("buraco negro")      -> resumo em portugues
    moedas()                       -> {"dolar": 5.58, "euro": 6.05, "bitcoin": 333000.0}
    hoje_na_historia()             -> (ano, texto) de um fato que aconteceu neste dia
    estacao_espacial()             -> onde a Estacao Espacial Internacional esta agora
    clima("Santos")                -> (cidade, temperatura, descricao, umidade) pelo Open-Meteo
"""
import random
import re
from datetime import datetime

import requests

H = {"User-Agent": "MikeRoboEscolar/1.0 (projeto escolar de robotica)"}
TEMPO = 8


def _get(url, **params):
    try:
        r = requests.get(url, params=params or None, headers=H, timeout=TEMPO)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print("[api] falhou:", url.split("/")[2], type(e).__name__)
        return None


def resumir(texto, frases=2, max_chars=320):
    """Primeiras frases de um texto, para falar em voz alta."""
    partes = re.split(r"(?<=[.!?])\s+", (texto or "").strip())
    out = ""
    for p in partes[:frases]:
        if out and len(out) + len(p) > max_chars:
            break
        out = (out + " " + p).strip()
    out = re.sub(r"\s*\([^)]*\)", "", out)              # tira parenteses (pronuncia, datas...)
    return out[:max_chars]


# ---------------------------------------------------------------- Wikipedia
def wikipedia(termo):
    busca = _get("https://pt.wikipedia.org/w/api.php", action="query", list="search", srsearch=termo,
                 format="json", srlimit=1)
    if not busca or not busca.get("query", {}).get("search"):
        return None
    titulo = busca["query"]["search"][0]["title"]
    s = _get("https://pt.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(titulo))
    if not s or not s.get("extract"):
        return None
    return resumir(s["extract"])


# ---------------------------------------------------------------- moedas
def moedas():
    d = _get("https://economia.awesomeapi.com.br/json/last/USD-BRL,EUR-BRL,BTC-BRL")
    if not d:
        return None
    try:
        return {"dolar": float(d["USDBRL"]["bid"]), "euro": float(d["EURBRL"]["bid"]),
                "bitcoin": float(d["BTCBRL"]["bid"])}
    except (KeyError, ValueError):
        return None


def reais_falado(v):
    """5.5895 -> '5 reais e 59 centavos'"""
    reais = int(v)
    cent = int(round((v - reais) * 100))
    if cent == 100:
        reais, cent = reais + 1, 0
    txt = f"{reais} {'real' if reais == 1 else 'reais'}"
    return txt + (f" e {cent} centavos" if cent else "")


# ---------------------------------------------------------------- hoje na historia
def hoje_na_historia():
    hoje = datetime.now()
    d = _get(f"https://api.wikimedia.org/feed/v1/wikipedia/pt/onthisday/events/{hoje.month:02d}/{hoje.day:02d}")
    if not d or not d.get("events"):
        return None
    ok = [e for e in d["events"] if e.get("text") and not _triste(e["text"])]
    legais = [e for e in ok if _legal(e["text"])]          # ciencia, espaco, invencoes, esporte, arte...
    if legais:
        ev = random.choice(legais)
        return ev.get("year"), resumir(ev["text"], 1, 220)
    n = _get(f"https://api.wikimedia.org/feed/v1/wikipedia/pt/onthisday/births/{hoje.month:02d}/{hoje.day:02d}")
    gente = [b for b in (n or {}).get("births", []) if b.get("text") and _legal(b["text"])]
    if gente:
        b = random.choice(gente[:20])
        return b.get("year"), "nasceu " + resumir(b["text"], 1, 200)
    return None


_PALAVRAS_LEGAIS = ("espac", "lança", "lanç", "satélite", "lua", "planeta", "nasa", "astron", "invent", "descob",
                    "cient", "ciênc", "inaugur", "estreia", "estréia", "filme", "música", "musico", "músico", "cantor",
                    "banda", "disco", "álbum", "futebol", "copa", "olimp", "campeã", "recorde", "computador",
                    "internet", "robô", "video game", "videogame", "jogo", "livro", "escritor", "pintor", "artista",
                    "ator", "atriz", "museu", "parque", "patente", "avião", "voo", "foguete", "telescópio", "patrimônio",
                    "ambiental", "vacina", "medicina", "prêmio nobel", "físic", "químic", "matemát", "engenheir")


def _legal(texto):
    t = texto.lower()
    return any(p in t for p in _PALAVRAS_LEGAIS) and not _triste(texto)


# o Mike fala com criancas: nada de guerra, morte, atentado...
_PALAVRAS_TRISTES = ("mort", "mata", "morre", "morr", "assassin", "atentado", "ataque", "guerra", "massacre",
                     "bomba", "explos", "terror", "acidente", "naufrag", "genoc", "execu", "fuzil", "vítima",
                     "vitima", "ferid", "invas", "golpe", "suic", "tiro", "sequestr", "incêndio", "incendio",
                     "terremoto", "sismo", "tsunami", "furacão", "epidemia", "prisão", "preso", "nazi", "holocausto",
                     "batalha", "combate", "conflito", "guerrilh", "revolu", "comunis", "marxis", "ditad", "polític", "militar", "exército", "bombarde", "escrav", "crime", "desastre", "queda")


def _triste(texto):
    t = texto.lower()
    return any(p in t for p in _PALAVRAS_TRISTES)


# ---------------------------------------------------------------- estacao espacial
def estacao_espacial():
    iss = _get("https://api.wheretheiss.at/v1/satellites/25544")
    if not iss:
        return None
    lat, lon = iss["latitude"], iss["longitude"]
    g = _get("https://api.bigdatacloud.net/data/reverse-geocode-client", latitude=lat, longitude=lon,
             localityLanguage="pt") or {}
    lugar = g.get("countryName") or g.get("locality") or ""
    if g.get("countryName") and g.get("principalSubdivision"):
        lugar = f"{g['principalSubdivision']}, {g['countryName']}"
    return {"lugar": lugar, "altitude": iss["altitude"], "velocidade": iss["velocity"], "lat": lat, "lon": lon}


# ---------------------------------------------------------------- clima (Open-Meteo, sem chave)
WMO = {0: "céu limpo", 1: "quase sem nuvens", 2: "parcialmente nublado", 3: "nublado", 45: "neblina", 48: "neblina",
       51: "garoa fraca", 53: "garoa", 55: "garoa forte", 61: "chuva fraca", 63: "chuva", 65: "chuva forte",
       71: "neve fraca", 73: "neve", 75: "neve forte", 80: "pancadas de chuva", 81: "pancadas de chuva",
       82: "pancadas fortes de chuva", 95: "trovoadas", 96: "trovoadas com granizo", 99: "trovoadas com granizo"}


def descrever_tempo(codigo):
    return WMO.get(int(codigo), "tempo instável")


def clima(cidade):
    g = _get("https://geocoding-api.open-meteo.com/v1/search", name=cidade, language="pt", count=1)
    if not g or not g.get("results"):
        return None
    lugar = g["results"][0]
    m = _get("https://api.open-meteo.com/v1/forecast", latitude=lugar["latitude"], longitude=lugar["longitude"],
             current="temperature_2m,weather_code,relative_humidity_2m", timezone="auto")
    if not m or "current" not in m:
        return None
    c = m["current"]
    return lugar["name"], c["temperature_2m"], descrever_tempo(c["weather_code"]), c["relative_humidity_2m"]
