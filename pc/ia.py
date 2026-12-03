"""IA local e gratuita com o Ollama (funciona sem internet depois de baixar o modelo).

Instalar uma vez:
    1. baixe e instale o Ollama: https://ollama.com/download
    2. no terminal:  ollama pull llama3.2:3b
O Ollama fica rodando sozinho no Windows depois de instalado.
"""
import re
import threading

import requests

import config


class IAIndisponivel(Exception):
    pass


class IA:
    def __init__(self, modelo=config.OLLAMA_MODELO, url=config.OLLAMA_URL, memoria=10):
        self.modelo, self.url, self.memoria = modelo, url, memoria
        self.historico = []

    def aquecer(self):
        """Carrega o modelo na memoria em segundo plano, para a primeira resposta nao demorar."""
        def carregar():
            try:
                requests.post(self.url.replace("/api/chat", "/api/generate"),
                              json={"model": self.modelo, "keep_alive": config.OLLAMA_MANTER}, timeout=120)
            except Exception:
                pass
        threading.Thread(target=carregar, daemon=True).start()

    def perguntar(self, texto):
        msgs = [{"role": "system", "content": config.PERSONALIDADE + sobre_o_mike()}]
        msgs += self.historico[-self.memoria:]
        msgs.append({"role": "user", "content": texto})
        try:
            r = requests.post(self.url, json={
                "model": self.modelo, "messages": msgs, "stream": False, "keep_alive": config.OLLAMA_MANTER,
                "options": {"num_predict": 150, "temperature": 0.8},
            }, timeout=90)
        except requests.exceptions.ConnectionError:
            raise IAIndisponivel("O Ollama nao esta rodando")
        if r.status_code == 404:
            raise IAIndisponivel(f"Modelo {self.modelo} nao instalado. Rode: ollama pull {self.modelo}")
        r.raise_for_status()
        resposta = limpar(r.json().get("message", {}).get("content", ""))
        self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": resposta}]
        return resposta

    def perguntar_em_frases(self, texto):
        """Igual a perguntar, mas vai devolvendo frase por frase enquanto a IA ainda escreve
        (o Mike comeca a falar a primeira frase sem esperar a resposta inteira)."""
        import json as _json
        msgs = [{"role": "system", "content": config.PERSONALIDADE + sobre_o_mike()}]
        msgs += self.historico[-self.memoria:]
        msgs.append({"role": "user", "content": texto})
        try:
            r = requests.post(self.url, json={
                "model": self.modelo, "messages": msgs, "stream": True, "keep_alive": config.OLLAMA_MANTER,
                "options": {"num_predict": 150, "temperature": 0.8},
            }, timeout=90, stream=True)
        except requests.exceptions.ConnectionError:
            raise IAIndisponivel("O Ollama nao esta rodando")
        if r.status_code == 404:
            raise IAIndisponivel(f"Modelo {self.modelo} nao instalado. Rode: ollama pull {self.modelo}")
        r.raise_for_status()
        buf, tudo = "", ""
        for linha in r.iter_lines():
            if not linha:
                continue
            pedaco = _json.loads(linha).get("message", {}).get("content", "")
            buf += pedaco
            tudo += pedaco
            while True:
                corte = _fim_de_frase(buf)
                if corte is None:
                    break
                frase, buf = limpar(buf[:corte]), buf[corte:]
                if frase:
                    yield frase
        if limpar(buf):
            yield limpar(buf)
        self.historico += [{"role": "user", "content": texto}, {"role": "assistant", "content": limpar(tudo)}]

    def tarefa(self, instrucao, texto):
        """Pergunta avulsa (sem personalidade nem memoria), ex.: traduzir."""
        try:
            r = requests.post(self.url, json={
                "model": self.modelo, "stream": False, "keep_alive": config.OLLAMA_MANTER,
                "messages": [{"role": "system", "content": instrucao}, {"role": "user", "content": texto}],
                "options": {"num_predict": 80, "temperature": 0.2},
            }, timeout=60)
        except requests.exceptions.ConnectionError:
            raise IAIndisponivel("O Ollama nao esta rodando")
        r.raise_for_status()
        return limpar(r.json().get("message", {}).get("content", ""))

    def esquecer(self):
        self.historico = []


def sobre_o_mike():
    """Fatos do arquivo sobre_o_mike.txt (linhas sem #), para a IA responder certo sobre o projeto."""
    import os
    arq = os.path.join(config.PASTA, "sobre_o_mike.txt")
    if not os.path.exists(arq):
        return ""
    with open(arq, encoding="utf-8") as f:
        fatos = [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
    if not fatos:
        return ""
    return (" Fatos verdadeiros sobre voce (use quando perguntarem sobre voce ou o projeto, "
            "e nao invente outros detalhes do projeto): " + " ".join(fatos))


def _fim_de_frase(buf, minimo=20):
    """Onde termina a primeira frase completa (com pelo menos `minimo` letras) ou None."""
    for m in re.finditer(r"[.!?]+\s", buf):
        if m.end() >= minimo:
            return m.end()
    return None


def limpar(texto):
    """Tira o que nao fica bom falado: asteriscos, emojis, markdown."""
    t = re.sub(r"[*_#`>]", "", texto)
    t = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", "", t)
    return re.sub(r"\s+", " ", t).strip()
