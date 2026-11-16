# Métricas do Tupã

Gerado por `python -m tools.metricas` (script `tools/metricas.py`). Não edite à mão.

## Regra de leitura

- **Esforço do usuário** é sempre comparado com o **C++ manual** (`firmware/teste_hardware.ino`).
- A razão **Tupã → C++ gerado** mede o **trabalho que o compilador faz**, não um ganho do usuário sobre um programador.
- O C++ gerado inclui debounce, tratamento de UIDs e checagens que o manual não tem; por isso gerado e manual não são equivalentes linha a linha.

## Método de contagem

- **Linhas de código**: linhas não vazias depois de remover comentários (`#` no Tupã, `//` e `/* */` no C++).
- **Tokens**: `.tupa` pelo lexer do Tupã (sem espaços, comentários e EOF). C++ por regex: literal de string/char, identificador, número (decimal/hex), operador de 1 ou 2 caracteres e pontuação, sobre o código sem comentários.
- **Caracteres digitados**: código sem comentários e sem nenhum espaço em branco (espaço, tab, quebra de linha).
- **Configuração de hardware**: linhas com `#include`, `#define`, `pinMode`, `SPI.begin`, `PCD_Init`, `Serial.begin` ou número de pino literal (argumento numérico de `pinMode`/`digitalRead`/`digitalWrite`/`SPI.begin`).
- **Conceitos**: checklist por regex sobre o que o autor precisa escrever.
- **Tempo**: `tupa build` por `python -m compilador build` (processo novo, inclui a partida do Python), 5 execuções; `arduino-cli compile` (`esp32:esp32:esp32wrover`), 3 execuções.

## controle_nfc

| Métrica | Tupã | C++ gerado |
|---|---:|---:|
| Linhas totais | 17 | 126 |
| Linhas de código | 12 | 100 |
| Tokens | 52 | 744 |
| Caracteres digitados | 147 | 2468 |
| Linhas de configuração de hardware | 0 | 15 |

Conceitos de hardware que o autor precisa escrever:

| Conceito | Tupã | C++ gerado |
|---|:-:|:-:|
| pino | não | sim |
| modo de entrada / pull-up | não | sim |
| SPI | não | sim |
| debounce | não | sim |
| timeout | não | sim |
| protocolo RC522 | não | sim |
| setup/loop | não | sim |

Conceitos exigidos: Tupã 0/7, gerado 7/7.

Derivados:

- Cada linha de Tupã gera **8,3 linhas de C++** (trabalho do compilador).
- **88,0% do código** é escrito pelo compilador.

Tempo: `tupa build` 0,116 s em média (dp 0,004 s, 5 execuções).
`arduino-cli compile`: 28,6 s em média (3 execuções).

## teste_hardware

| Métrica | Tupã | C++ gerado | C++ manual |
|---|---:|---:|---:|
| Linhas totais | 33 | 139 | 67 |
| Linhas de código | 23 | 112 | 51 |
| Tokens | 96 | 789 | 402 |
| Caracteres digitados | 357 | 2701 | 1318 |
| Linhas de configuração de hardware | 0 | 16 | 15 |

Conceitos de hardware que o autor precisa escrever:

| Conceito | Tupã | C++ gerado | C++ manual |
|---|:-:|:-:|:-:|
| pino | não | sim | sim |
| modo de entrada / pull-up | não | sim | sim |
| SPI | não | sim | sim |
| debounce | não | sim | não |
| timeout | não | não | não |
| protocolo RC522 | não | sim | sim |
| setup/loop | não | sim | sim |

Conceitos exigidos: Tupã 0/7, gerado 6/7, manual 5/7.

Derivados:

- Cada linha de Tupã gera **4,9 linhas de C++** (trabalho do compilador).
- **79,5% do código** é escrito pelo compilador.
- Contra o C++ manual: **2,2x menos linhas** (54,9%), **4,2x menos tokens** (76,1%), **3,7x menos caracteres** (72,9%).

Tempo: `tupa build` 0,120 s em média (dp 0,014 s, 5 execuções).
`arduino-cli compile`: 25,8 s em média (3 execuções).
