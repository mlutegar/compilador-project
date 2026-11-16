"""Métricas do Tupã (P18): Tupã x C++ gerado x C++ manual.

Uso:  python -m tools.metricas            # escreve docs/metricas.md e docs/metricas.json
      python -m tools.metricas --sem-arduino

Método (resumo; o texto completo vai para docs/metricas.md):
  * linhas de código: linhas não vazias que sobram depois de remover comentários
    (# no Tupã; // e /* */ no C++, respeitando strings);
  * tokens: .tupa com o lexer do próprio Tupã (sem espaços, comentários e EOF);
    C++ com regex (string/char literal, identificador, número, operador de 1 ou 2
    caracteres), depois de remover comentários;
  * caracteres digitados: tamanho do código sem comentários e sem nenhum espaço em
    branco (espaço, tab, quebra de linha); o conteúdo de strings conta sem espaços;
  * linhas de configuração de hardware (C++): #include, #define, pinMode,
    SPI.begin, PCD_Init, Serial.begin e linhas com número de pino literal
    (argumento numérico de pinMode/digitalRead/digitalWrite/SPI.begin ou
    #define NOME <número>). Cada linha conta uma vez.
  * conceitos: checklist por regex sobre o código-fonte que o autor escreve.
"""

import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from compilador.lexer import tokenizar  # noqa: E402

ARDUINO_CLI = r"C:\Users\mlute\arduino-cli-bin\arduino-cli.exe"
FQBN = "esp32:esp32:esp32wrover"

PROGRAMAS = {
    "controle_nfc": "examples/controle_nfc.tupa",
    "teste_hardware": "examples/teste_hardware.tupa",
}
MANUAL = {"teste_hardware": "firmware/teste_hardware.ino"}


# ---------------------------------------------------------------- limpeza

def sem_comentarios_tupa(txt):
    saida = []
    for linha in txt.splitlines():
        em_str, corte = False, len(linha)
        for i, c in enumerate(linha):
            if c == '"':
                em_str = not em_str
            elif c == "#" and not em_str:
                corte = i
                break
        saida.append(linha[:corte])
    return "\n".join(saida)


def sem_comentarios_cpp(txt):
    saida, i, n = [], 0, len(txt)
    while i < n:
        c = txt[i]
        if c in "\"'":
            j = i + 1
            while j < n and txt[j] != c:
                j += 2 if txt[j] == "\\" else 1
            saida.append(txt[i:j + 1])
            i = j + 1
        elif txt.startswith("//", i):
            while i < n and txt[i] != "\n":
                i += 1
        elif txt.startswith("/*", i):
            j = txt.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            saida.append(c)
            i += 1
    return "".join(saida)


def linhas_codigo(limpo):
    return [l for l in limpo.splitlines() if l.strip()]


# ---------------------------------------------------------------- contagens

_TOKEN_CPP = re.compile(
    r"""\"(?:\\.|[^"\\])*\"|'(?:\\.|[^'\\])*'"""   # strings e chars
    r"""|[A-Za-z_][A-Za-z0-9_]*"""                  # identificadores
    r"""|0[xX][0-9A-Fa-f]+|[0-9]+(?:\.[0-9]+)?"""    # números
    r"""|::|->|\+\+|--|==|!=|<=|>=|&&|\|\||<<|>>|\+=|-=|\*=|/=|#"""  # operadores de 2
    r"""|[^\sA-Za-z0-9_]"""                          # operador/pontuação de 1
)


def medir(texto, tipo):
    """tipo: 'tupa' ou 'cpp'."""
    if tipo == "tupa":
        limpo = sem_comentarios_tupa(texto)
        tokens = len([t for t in tokenizar(texto) if t.tipo != "TK_EOF"])
    else:
        limpo = sem_comentarios_cpp(texto)
        tokens = len(_TOKEN_CPP.findall(limpo))
    return {
        "linhas_totais": len(texto.splitlines()),
        "linhas_codigo": len(linhas_codigo(limpo)),
        "tokens": tokens,
        "caracteres": len(re.sub(r"\s+", "", limpo)),
        "config_hw": config_hw(limpo, tipo),
        "conceitos": conceitos(limpo, tipo),
    }


_CONFIG = [
    r"#\s*include", r"#\s*define", r"\bpinMode\s*\(", r"\bSPI\s*\.\s*begin",
    r"PCD_Init", r"\bSerial\s*\.\s*begin",
    r"\b(?:pinMode|digitalRead|digitalWrite)\s*\(\s*\d+",
    r"\bSPI\s*\.\s*begin\s*\([^)]*\d",
    r"#\s*define\s+\w+\s+\d+",
]


def config_hw(limpo, tipo):
    if tipo == "tupa":
        # No Tupã a mesma busca roda sobre o fonte; botao(1) é índice lógico do
        # catálogo da placa, não um pino, e não entra na contagem.
        pass
    pad = [re.compile(p) for p in _CONFIG]
    return sum(1 for l in linhas_codigo(limpo) if any(p.search(l) for p in pad))


CONCEITOS = [
    ("pino", r"\bpinMode\s*\(|#\s*define\s+\w*(?:PIN|BTN|LED\w*|BOTAO\w*|NFC_\w+)\w*\s+\d+"
             r"|\b(?:digitalRead|digitalWrite)\s*\("),
    ("modo de entrada / pull-up", r"INPUT_PULLUP|\bINPUT\b|\bOUTPUT\b"),
    ("SPI", r"\bSPI\b"),
    ("debounce", r"debounce|DEBOUNCE|millis\s*\(\s*\)\s*-"),
    ("timeout", r"timeout|TIMEOUT|\bmillis\s*\(\s*\)\s*-\s*\w+\s*[<>]\s*\w*(?:TEMPO|MS)\w*"),
    ("protocolo RC522", r"MFRC522|PCD_|PICC_"),
    ("setup/loop", r"\bvoid\s+(?:setup|loop)\s*\("),
]


def conceitos(limpo, tipo):
    return {nome: bool(re.search(p, limpo)) for nome, p in CONCEITOS}


# ---------------------------------------------------------------- tempo

def _rodar(cmd, **kw):
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return time.perf_counter() - t0, r


def tempo_tupa(arquivo, n=5):
    tmp = tempfile.mkdtemp(prefix="tupa_t_")
    try:
        ts = []
        for _ in range(n):
            dt, r = _rodar([sys.executable, "-m", "compilador", "build", arquivo,
                            "-o", os.path.join(tmp, "s")], cwd=RAIZ)
            if r.returncode != 0:
                raise RuntimeError(r.stderr)
            ts.append(dt)
        return ts
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def tempo_arduino(ino, n=3):
    if not os.path.exists(ARDUINO_CLI):
        return None, "arduino-cli não encontrado"
    ts = []
    for i in range(n):
        dt, r = _rodar([ARDUINO_CLI, "compile", "--fqbn", FQBN, os.path.dirname(ino)])
        if r.returncode != 0:
            return None, "falha: " + (r.stderr or r.stdout).strip().splitlines()[-1][:120]
        ts.append(dt)
    return ts, None


# ---------------------------------------------------------------- principal

def gerar(arquivo, destino):
    r = subprocess.run([sys.executable, "-m", "compilador", "build", arquivo, "-o", destino],
                       cwd=RAIZ, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    pasta = destino.rstrip("/\\")
    return os.path.join(pasta, os.path.basename(pasta) + ".ino")


def ler(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def pct(x):
    return f"{x:.1f}".replace(".", ",") + "%"


def num(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    usar_arduino = "--sem-arduino" not in argv
    tmp = tempfile.mkdtemp(prefix="tupa_m_")
    dados = {}
    try:
        for nome, rel in PROGRAMAS.items():
            ino = gerar(rel, os.path.join(tmp, nome))
            d = {"tupa": medir(ler(rel), "tupa"),
                 "gerado": medir(open(ino, encoding="utf-8").read(), "cpp")}
            if nome in MANUAL:
                d["manual"] = medir(ler(MANUAL[nome]), "cpp")
            ts = tempo_tupa(rel)
            d["tempo_tupa"] = {"media_s": statistics.mean(ts), "dp_s": statistics.pstdev(ts),
                               "execucoes": len(ts)}
            if usar_arduino:
                ta, erro = tempo_arduino(ino)
                d["tempo_arduino"] = ({"media_s": statistics.mean(ta), "execucoes": len(ta)}
                                      if ta else {"erro": erro})
            # derivados
            t, g = d["tupa"], d["gerado"]
            d["derivados"] = {
                "razao_gerado_tupa": g["linhas_codigo"] / t["linhas_codigo"],
                "pct_compilador": 1 - t["linhas_codigo"] / g["linhas_codigo"],
            }
            if "manual" in d:
                m = d["manual"]
                d["derivados"].update({
                    "reducao_linhas_x": m["linhas_codigo"] / t["linhas_codigo"],
                    "reducao_tokens_x": m["tokens"] / t["tokens"],
                    "reducao_caracteres_x": m["caracteres"] / t["caracteres"],
                    "reducao_linhas_pct": 1 - t["linhas_codigo"] / m["linhas_codigo"],
                    "reducao_tokens_pct": 1 - t["tokens"] / m["tokens"],
                    "reducao_caracteres_pct": 1 - t["caracteres"] / m["caracteres"],
                })
            dados[nome] = d
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    with open(os.path.join(RAIZ, "docs", "metricas.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
    with open(os.path.join(RAIZ, "docs", "metricas.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(relatorio(dados))
    print("docs/metricas.md escrito")
    return 0


def relatorio(dados):
    o = []
    o.append("# Métricas do Tupã\n")
    o.append("Gerado por `python -m tools.metricas` (script `tools/metricas.py`). "
             "Não edite à mão.\n")
    o.append("## Regra de leitura\n")
    o.append("- **Esforço do usuário** é sempre comparado com o **C++ manual** "
             "(`firmware/teste_hardware.ino`).\n"
             "- A razão **Tupã → C++ gerado** mede o **trabalho que o compilador faz**, "
             "não um ganho do usuário sobre um programador.\n"
             "- O C++ gerado inclui debounce, tratamento de UIDs e checagens que o manual "
             "não tem; por isso gerado e manual não são equivalentes linha a linha.\n")
    o.append("## Método de contagem\n")
    o.append("- **Linhas de código**: linhas não vazias depois de remover comentários "
             "(`#` no Tupã, `//` e `/* */` no C++).\n"
             "- **Tokens**: `.tupa` pelo lexer do Tupã (sem espaços, comentários e EOF). "
             "C++ por regex: literal de string/char, identificador, número (decimal/hex), "
             "operador de 1 ou 2 caracteres e pontuação, sobre o código sem comentários.\n"
             "- **Caracteres digitados**: código sem comentários e sem nenhum espaço em "
             "branco (espaço, tab, quebra de linha).\n"
             "- **Configuração de hardware**: linhas com `#include`, `#define`, `pinMode`, "
             "`SPI.begin`, `PCD_Init`, `Serial.begin` ou número de pino literal "
             "(argumento numérico de `pinMode`/`digitalRead`/`digitalWrite`/`SPI.begin`).\n"
             "- **Conceitos**: checklist por regex sobre o que o autor precisa escrever.\n"
             "- **Tempo**: `tupa build` por `python -m compilador build` (processo novo, "
             "inclui a partida do Python), 5 execuções; `arduino-cli compile` "
             "(`esp32:esp32:esp32wrover`), 3 execuções.\n")
    for nome, d in dados.items():
        t, g = d["tupa"], d["gerado"]
        m = d.get("manual")
        o.append(f"## {nome}\n")
        cab = "| Métrica | Tupã | C++ gerado |" + (" C++ manual |" if m else "")
        sep = "|---|---:|---:|" + ("---:|" if m else "")
        o += [cab, sep]
        for rot, k in [("Linhas totais", "linhas_totais"), ("Linhas de código", "linhas_codigo"),
                       ("Tokens", "tokens"), ("Caracteres digitados", "caracteres"),
                       ("Linhas de configuração de hardware", "config_hw")]:
            o.append(f"| {rot} | {t[k]} | {g[k]} |" + (f" {m[k]} |" if m else ""))
        o.append("")
        o.append("Conceitos de hardware que o autor precisa escrever:\n")
        o.append("| Conceito | Tupã | C++ gerado |" + (" C++ manual |" if m else ""))
        o.append("|---|:-:|:-:|" + (":-:|" if m else ""))
        sn = lambda b: "sim" if b else "não"
        for c in t["conceitos"]:
            o.append(f"| {c} | {sn(t['conceitos'][c])} | {sn(g['conceitos'][c])} |"
                     + (f" {sn(m['conceitos'][c])} |" if m else ""))
        o.append("")
        o.append(f"Conceitos exigidos: Tupã {sum(t['conceitos'].values())}/7, "
                 f"gerado {sum(g['conceitos'].values())}/7"
                 + (f", manual {sum(m['conceitos'].values())}/7." if m else "."))
        o.append("")
        dv = d["derivados"]
        o.append("Derivados:\n")
        o.append(f"- Cada linha de Tupã gera **{num(dv['razao_gerado_tupa'])} linhas de C++** "
                 "(trabalho do compilador).")
        o.append(f"- **{pct(dv['pct_compilador'] * 100)} do código** é escrito pelo compilador.")
        if m:
            o.append(f"- Contra o C++ manual: **{num(dv['reducao_linhas_x'])}x menos linhas** "
                     f"({pct(dv['reducao_linhas_pct'] * 100)}), "
                     f"**{num(dv['reducao_tokens_x'])}x menos tokens** "
                     f"({pct(dv['reducao_tokens_pct'] * 100)}), "
                     f"**{num(dv['reducao_caracteres_x'])}x menos caracteres** "
                     f"({pct(dv['reducao_caracteres_pct'] * 100)}).")
        o.append("")
        tt = d["tempo_tupa"]
        o.append(f"Tempo: `tupa build` {num(tt['media_s'], 3)} s em média "
                 f"(dp {num(tt['dp_s'], 3)} s, {tt['execucoes']} execuções).")
        ta = d.get("tempo_arduino")
        if ta:
            o.append("`arduino-cli compile`: " + (f"{num(ta['media_s'], 1)} s em média "
                     f"({ta['execucoes']} execuções)." if "media_s" in ta else ta["erro"]))
        o.append("")
    return "\n".join(o)


if __name__ == "__main__":
    sys.exit(main())
