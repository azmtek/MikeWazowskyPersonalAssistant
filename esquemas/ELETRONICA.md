# Mike: eletrônica

Desenho completo: `esquema_ligacoes.png` (o `.svg` é o mesmo desenho e dá para abrir no navegador com zoom).

## Ideia geral

```
PC ──USB──► Pico ──sinal (laranja)──► 11 servos SG90
                                        ▲
Pilhas 4×AA ──► Etapa Shield(s) ──+ e GND──┘
        GND das placas ──────────► GND do Pico   (terra comum)
```

* O **Pico** recebe energia **só da USB** do PC. Ele só manda o sinal para os servos.
* Os **servos** recebem energia **só das pilhas**, pela placa.
* Os GNDs precisam estar juntos (placa ↔ Pico). Sem isso, os servos tremem ou não obedecem.

## Tabela de ligação

| Placa | Conector | Servo | Função | Pino do Pico |
|---|---|---|---|---|
| Shield 1 | 1 | OX | olho: lados | **GP2** |
| Shield 1 | 2 | OY | olho: cima/baixo | **GP3** |
| Shield 1 | 3 | PAL | pálpebra | **GP4** |
| Shield 1 | 4 | MIC | braço do microfone | **GP5** |
| Shield 1 | 5 | S1 | ombro frente/trás | **GP6** |
| Shield 1 | 6 | S2 | ombro para o lado | **GP7** |
| Shield 1 | 7 | S3 | cotovelo | **GP8** |
| Shield 2 ou barra | 1 | F1 | dedo indicador | **GP9** |
| Shield 2 ou barra | 2 | F2 | dedo médio | **GP10** |
| Shield 2 ou barra | 3 | F3 | anelar + mínimo | **GP11** |
| Shield 2 ou barra | 4 | F4 | polegar | **GP12** |
| as duas placas | GND | – | terra comum | **GND do Pico** (ex.: pino 38) |

O conector de cada servo segue a placa: **marrom = GND, vermelho = +, laranja = sinal**.
O sinal de cada conector sai na fileira de cima da placa. De lá, vai um jumper até o GP da tabela.
Se ligar num pino diferente, basta mudar o número na tabela `SERVOS` do `firmware/main.py`.

## Os 4 servos que não cabem na primeira placa

A Etapa Shield tem 7 conectores e o Mike tem 11 servos. Escolha uma opção:

1. **Segunda Etapa Shield (recomendado, se a escola tiver).** Ligue as pilhas nas duas placas, em paralelo
   (+ com +, − com −), e ponha um jumper GND da segunda placa no Pico.
2. **Barra de pinos soldada (se não tiver outra placa).** Numa placa perfurada, solde 4 colunas de 3
   pinos macho (barra 3×4):
   * uma linha inteira ligada ao **+ das pilhas** (fio vermelho, ≥ 0,5 mm²)
   * uma linha inteira ligada ao **GND das pilhas** (fio marrom/preto)
   * a outra linha tem 4 pinos de sinal separados, cada um com um jumper até GP9, GP10, GP11 e GP12
   * um capacitor eletrolítico de 470–1000 µF / 10 V entre + e GND (perna − no GND)

   Pode ficar dentro do antebraço ou do corpo, perto dos dedos, para os fios ficarem curtos.

## Energia

* **4×AA alcalinas = ~6 V** (o máximo do SG90). **4×AA recarregáveis NiMH = 4,8 V**: mais seguro e
  aguenta mais corrente. Prefira as recarregáveis.
* Coloque uma **chave liga/desliga** no fio + das pilhas.
* Cada SG90 puxa até ~0,7 A quando força. Com os 11 se mexendo ao mesmo tempo, a tensão das pilhas
  cai. Se o Mike "engasgar" ou o Pico reiniciar, troque as pilhas e confira o capacitor.
  O firmware já move devagar (rampa) para evitar picos.
* **Nunca** ligue o + das pilhas no Pico (VSYS/VBUS), porque com a USB junto isso pode queimar o Pico ou o PC.

## Teste por partes (na ordem)

1. Só o olho na Shield 1 (GP2, GP3, GP4) + pilhas + GND comum → `python calibrar.py`.
2. Some o MIC e o ombro/cotovelo → teste pelo Shell do Thonny: `MIC=80`, `S1=60`, `HOME`.
3. Some os dedos na segunda placa/barra → `F1=120` etc.
4. Rode o `python mike.py`.

Se um servo não mexer: confira se o GND está em comum, se as pilhas estão carregadas e se o jumper do sinal está no GP certo.
Rode `LIST` no Thonny para ver a tabela de pinos que está gravada no Pico.
