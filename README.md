# Mike: código base

O PC faz tudo: ouve, fala, vê pela câmera e pensa com a IA. O Raspberry Pi Pico só mexe os
servos (sinal direto dos pinos GP; energia pelas pilhas na placa Etapa Shield) e recebe os comandos pela USB.

```
MikeWazowsky/
├── firmware/
│   └── main.py              → vai DENTRO do Pico (Thonny)
└── pc/
    ├── mike.py              → programa principal (rode este)
    ├── calibrar.py          → calibra o olho pelo teclado
    ├── configurar_pico.py   → grava o firmware na Pico (A, B ou UNICA), sem Thonny
    ├── config.py            → porta, câmera, voz, IA, limites padrão do olho
    ├── pico.py              → conversa com o Pico pela USB
    ├── camera.py            → câmera: olho segue o rosto / modo imitação do braço
    ├── olhos.py             → lógica do olho (seguir, piscar, olhar em volta)
    ├── gestos.py            → pedra/papel/tesoura, contar dedos, mão do Mike
    ├── comportamento.py     → o que ele faz sozinho: acena para conhecidos, reage ao sorriso, cochila
    ├── pose_math.py         → seu braço (MediaPipe) → ângulos dos servos
    ├── voz.py               → ouvir (Google ou Vosk) e falar (gTTS ou voz do Windows)
    ├── comandos.py          → "Mike, ..." + qual comando foi pedido + contas
    ├── habilidades.py       → TUDO que o Mike sabe fazer (lista COMANDOS no fim)
    ├── ia.py                → IA local grátis (Ollama, sem internet)
    ├── rostos.py            → aprender e reconhecer rostos
    ├── jogo_da_velha.py     → jogo contra o Mike
    ├── test_*.py            → testes (python -m pytest)
    ├── requirements.txt     → bibliotecas
    ├── requirements-extra.txt
    └── .env.exemplo         → modelo para as senhas/chaves
```

## 1. Instalar (uma vez)

1. **Python 3.11** (ou 3.12) em python.org. Na instalação, marque *Add Python to PATH*.
2. No VS Code: *File > Open Folder* → `MikeWazowsky`. Depois, *Terminal > New Terminal*:
   ```
   cd pc
   python -m pip install -r requirements.txt
   ```
   Se der erro no PyAudio ou no MediaPipe, confira se o Python é 3.11 ou 3.12 (`python --version`).
3. **IA local (grátis, sem internet):** instale o Ollama (https://ollama.com/download) e rode
   `ollama pull llama3.2:3b` uma vez. Depois disso, funciona offline.
4. **Senhas e chaves (opcional, só para clima e e-mail):** no VS Code, crie o arquivo `pc/.env`
   copiando o `.env.exemplo` e preencha. **Nunca** coloque senha dentro do código.
5. **Pico:** instale o MicroPython no Pico (Thonny: *Ferramentas > Opções > Interpretador >
   MicroPython (Raspberry Pi Pico) > Instalar*). Abra `firmware/main.py` no Thonny e use
   *Salvar como > Raspberry Pi Pico > `main.py`*. **Feche o Thonny** antes de rodar o programa no PC,
   porque o Thonny ocupa a porta USB.

## 2. Calibrar o olho

```
python calibrar.py
```
Digite o comando e aperte Enter: `1/2/3` escolhe o servo (lados / cima-baixo / pálpebra), um número (ex. `75`) leva direto ao ângulo, `d`/`a` (±2°) e `c`/`z` (±10°) ajustam.
Marque com `n` = mínimo/fechada, `m` = máximo/aberta e `h` = centro. Teste com `t` e grave com `g`.
Leve o olho até **quase** encostar no limite e volte 3 a 5 graus antes de marcar.
Se depois o olho fugir de você em vez de te seguir, use `i` (inverter) nesse servo.

## 3. Rodar

```
python mike.py                  # tudo
python mike.py --teclado        # digita em vez de falar (testar sem microfone)
python mike.py --sem-pico       # sem o Pico (mostra os comandos no terminal)
python mike.py --sem-camera
python mike.py --imitar         # já começa copiando o seu braço
python mike.py --braco esquerdo
python -m pytest                # testes
```

Fale **"Mike"** e depois o pedido. Se falar só "Mike", ele responde "Oi?" e espera.

| Fale | O que acontece |
|---|---|
| que horas são / que dia é hoje | hora e data |
| quanto é 12 vezes 7 | contas (mais, menos, vezes, dividido, elevado) |
| conta uma piada / minha sorte | piada / frase do dia |
| anota na agenda comprar pilha / lê a agenda / limpa a agenda | agenda (`pc/dados/agenda.txt`) |
| como está o clima em Santos | clima (internet; usa a chave do `.env` se tiver, senão o Open-Meteo grátis) |
| o que é um buraco negro / quem foi Santos Dumont | resumo da Wikipédia |
| quanto tá o dólar | dólar e euro (AwesomeAPI) |
| o que aconteceu hoje na história | um fato legal deste dia (Wikipédia) |
| onde está a estação espacial | onde a ISS está agora |
| como se diz bom dia em inglês | tradução (pela IA local) |
| pesquisa robôs fofos / fórmula 1 | abre o Google |
| manda um e-mail | e-mail por voz; você digita o destinatário e ele confirma antes de enviar |
| lê esse texto | lê pela câmera (precisa do `requirements-extra.txt`) |
| jogo da velha | abre o jogo |
| me imita / para | liga e desliga a imitação do braço |
| aprende meu rosto / quem sou eu | reconhecimento de rosto |
| levanta os braços / abaixa / acena / pisca / seis sete | movimentos |
| dorme / acorda | fecha o olho e só acorda com "Mike, acorda" |
| esquece a conversa | zera a memória da IA |
| pedra papel e tesoura / jokenpô | joga com você pela câmera (e mostra a jogada com os dedos) |
| copia meus dedos / para | os dedos do Mike copiam os seus |
| mostra 3 dedos / conta nos dedos | mostra o número com a mão (até 4) |
| quantos dedos | conta os dedos que você mostra para a câmera |
| se apresenta | apresentação para o público (nomes da equipe em `EQUIPE` no `config.py`) |
| tira uma foto | selfie com moldura; a pessoa digita o e-mail e recebe a foto (precisa do Gmail no `.env`) |
| duelo de olhar | quem piscar primeiro perde (guarda o recorde do dia) |
| adivinha o número | ele pensa de 1 a 50 e fala "mais alto / mais baixo" |
| Mike mandou | só vale o que o Mike mandou (a câmera vê os seus braços) |
| quantas pessoas tem aqui | conta os rostos na câmera |
| me avisa em 5 minutos / quanto falta / cancela o cronômetro | cronômetro e lembrete |
| que jogos você tem | lista os jogos |
| **qualquer outra coisa** | a IA local responde como o Mike |

Sempre: o olho segue o seu rosto, pisca sozinho e olha em volta quando não vê ninguém.
Sozinho, sem ninguém pedir: **acena e fala oi** para quem ele já aprendeu o rosto, **comenta quando você sorri**
e **cochila** se ninguém aparecer por 90 s (acorda quando alguém chega). Liga/desliga no `config.py`
ou rode com `--sem-reacoes`.
Enquanto fala, o Mike levanta o braço do microfone.

## Dia da apresentação (sem babá)

* Dois cliques em **Mike (apresentacao)** na área de trabalho: abre com a **legenda grande** em tela cheia
  (arraste para o projetor). Se o programa cair, ele **reinicia sozinho**.
* `MODO_EVENTO = True` no `config.py`: "Mike, tchau" só se despede, não fecha. Para fechar: `q` na janela da câmera.
* Depois de conversar, ele ouve a próxima frase **sem precisar falar "Mike"** de novo (8 s).
* Sozinho: convida quem chega, acena para conhecidos, pisca de volta, reage a sorriso e susto, puxa assunto se
  ninguém pede nada, esquece a conversa quando a pessoa vai embora, cochila sem ninguém e acorda quando alguém chega.
* O que ele sabe sobre ele mesmo (para responder "como você foi feito?"): `pc/sobre_o_mike.txt`. Completem!
* Selfie por e-mail: no `pc/.env`, `EMAIL_USUARIO` e `EMAIL_SENHA` com uma **senha de app** do Gmail
  (Conta Google > Segurança > Verificação em duas etapas > Senhas de app). As fotos ficam em `pc/dados/fotos`.

## 4. Mudar ou criar coisas

* **Nova habilidade:** escreva uma função `def minha(m, t):` em `habilidades.py` e adicione
  `Comando("nome", minha, ["frase 1", "frase 2"])` na lista `COMANDOS`. Use `m.voz.falar(...)`,
  `m.voz.perguntar(...)`, `m.pico.mover(S1=90, MIC=100)` e `m.olho.piscar(time.time())`.
* **Jeito de falar da IA:** `PERSONALIDADE` em `config.py`.
* **Pino de cada servo:** tabela `SERVOS` no começo de `firmware/main.py`.
* **Sem internet:** a IA já é offline. Para ouvir offline, rode `pip install vosk`, baixe
  `vosk-model-small-pt-0.3` (alphacephei.com/vosk/models), descompacte em `pc/modelos/` e coloque
  `RECONHECIMENTO = "vosk"` no `config.py`. Para falar offline, use `FALA = "pyttsx3"`.
* **Anel de LED (se sobrar espaço):** coloque o pino em `LED_PIN` no `firmware/main.py`.
  O PC já manda as cores (verde = ouvindo, amarelo = pensando, azul = falando, vermelho = erro).

## Painel de botões, base que gira e anel de LED (opcional)

O firmware já vem pronto para estas peças. Sem elas ligadas, nada muda.

| Peça | Ligação na Pico | O que faz |
|---|---|---|
| Botão 1 | GP14 e GND | aperta e fala, sem precisar dizer "Mike" |
| Botão 2 | GP15 e GND | pedra, papel e tesoura |
| Botão 3 | GP17 e GND | tira uma foto |
| Botão 4 | GP22 e GND | conta uma piada |
| Motor de passo 28BYJ-48 + placa ULN2003 | IN1..IN4 → GP18..GP21, + → 5 V, − → GND | gira o corpo para quem está de lado |
| Anel WS2812 (NeoPixel) | DIN→GP16, 5V→VBUS, GND→GND | cores e arco-íris (mude `NUM_LEDS` no `firmware/main.py`) |

O que cada botão faz fica em `BOTOES` no `pc/config.py` (qualquer frase que você falaria para o Mike).
A base só gira com `BASE_LIGADA = True` no `config.py`; se girar para o lado errado, `BASE_INVERTER = True`.
Ela gira no máximo `BASE_LIMITE` graus para cada lado (para não enrolar os fios) e volta para a frente
quando ninguém aparece por 30 s.

Para testar sem as peças, rode `--teclado` e digite `/botao 1` ... `/botao 4`.

## Duas Picos

O mesmo `firmware/main.py` vai nas duas. Ligue **só uma Pico** na USB e grave (ou use as tarefas do VS Code
*Terminal > Run Task > Pico: gravar firmware como ...*):
```
python configurar_pico.py A     # Pico 1 + Shield 1: OX GP2, OY GP3, PAL GP4, MIC GP5, S1 GP6, S2 GP7, S3 GP8
python configurar_pico.py B     # Pico 2 + Shield 2: F1 GP2, F2 GP3, F3 GP4, F4 GP5
python configurar_pico.py UNICA # uma Pico só com os 11 servos (tabela de cima)
```
Depois ligue as duas: o `mike.py` acha as duas sozinho e manda cada servo para a Pico certa.
Os GNDs das duas Shields e das duas Picos precisam estar juntos.

## Protocolo PC → Pico (uma linha por comando)

`OX=90 OY=80 PAL=40` · `S1=90 S2=20 S3=45 F1=120 MIC=100` · `HOME` · `OFF` · `PING` · `LIST` · `QUEM` · `COR 0 255 0` · `ARCOIRIS`
Se o PC parar de mandar por 3 s, o Pico volta tudo para a posição de descanso.

Mecanismo dos dedos inspirado em "Webcam Controlled Robotic Hand" de AlejandroV404 (CC BY-NC 4.0). Uso pessoal.
