import { useCallback, useEffect, useState } from "react";
import Editor from "./Editor.jsx";
import Arvore from "./Arvore.jsx";

const ABAS = ["Tokens", "AST", "Erros", "C++", "Métricas", "Como gravar"];
const PINOS = [
  ["RC522 SS (SDA)", "GPIO 5"], ["RC522 RST", "GPIO 22"], ["RC522 SCK", "GPIO 18"],
  ["RC522 MISO", "GPIO 19"], ["RC522 MOSI", "GPIO 23"], ["LED verde", "GPIO 25"],
  ["LED vermelho", "GPIO 26"], ["Sensor IR (ativo em LOW)", "GPIO 34"],
  ["Botão 1 (INPUT_PULLUP)", "GPIO 4"],
];
const AUTORES = "Michel Lutegar, André Costa, Felipe Dutrain, Guilherme Lopes";

async function api(caminho, opcoes) {
  const r = await fetch(caminho, opcoes);
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    try { msg = (await r.json()).detail || msg; } catch { /* corpo não-JSON */ }
    throw new Error(msg);
  }
  return r.json();
}

export default function App() {
  const [exemplos, setExemplos] = useState([]);
  const [palavras, setPalavras] = useState(null);
  const [nome, setNome] = useState("");
  const [codigo, setCodigo] = useState("");
  const [res, setRes] = useState(null);
  const [aba, setAba] = useState("Tokens");
  const [carregando, setCarregando] = useState(false);
  const [falha, setFalha] = useState(null);
  const [foco, setFoco] = useState(null);
  const [copiado, setCopiado] = useState(false);

  useEffect(() => {
    Promise.all([api("/api/exemplos"), api("/api/linguagem")])
      .then(([ex, lg]) => {
        setExemplos(ex.exemplos);
        setPalavras(lg.palavras);
        const padrao = ex.exemplos.find((e) => e.nome === ex.padrao) || ex.exemplos[0];
        if (padrao) { setNome(padrao.nome); setCodigo(padrao.codigo); }
      })
      .catch((e) => setFalha(e.message));
  }, []);

  const compilar = useCallback(async () => {
    setCarregando(true);
    setFalha(null);
    try {
      const d = await api("/api/compilar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ codigo }),
      });
      setRes(d);
      setAba(d.erros.length ? "Erros" : "C++");
      if (d.erros.length) setFoco({ ...d.erros[0], n: Date.now() });
    } catch (e) {
      setFalha(e.message);
    } finally {
      setCarregando(false);
    }
  }, [codigo]);

  const escolher = (n) => {
    const ex = exemplos.find((e) => e.nome === n);
    if (ex) { setNome(n); setCodigo(ex.codigo); setRes(null); setFoco(null); }
  };

  const copiar = async () => {
    await navigator.clipboard.writeText(res.cpp);
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1500);
  };

  const baixar = () => {
    const base = (nome || "programa").replace(/\.[^.]+$/, "");
    const url = URL.createObjectURL(new Blob([res.cpp], { type: "text/plain;charset=utf-8" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${base}.ino` });
    a.click();
    URL.revokeObjectURL(url);
  };

  const nErros = res ? res.erros.length : 0;

  return (
    <div className="app">
      <header>
        <img src="/tupa-icone.png" alt="Tupã" className="logo" />
        <div className="titulo">
          <h1>Tupã <span>playground</span></h1>
          <p>Escreva Tupã, veja o C++ do ESP32.</p>
        </div>
        <div className="acoes">
          <select value={nome} onChange={(e) => escolher(e.target.value)} aria-label="Exemplos">
            {exemplos.map((e) => <option key={e.nome} value={e.nome}>{e.nome}</option>)}
          </select>
          <button className="primario" onClick={compilar} disabled={carregando || !palavras} title="Ctrl+Enter">
            {carregando ? "Compilando…" : "▶ Compilar"}
          </button>
        </div>
      </header>

      {falha && <div className="falha" role="alert">Falha: {falha}</div>}

      <main>
        <section className="painel painel-editor">
          <div className="painel-titulo">Tupã <small>Ctrl+Enter compila</small></div>
          {palavras && (
            <Editor valor={codigo} aoMudar={setCodigo} aoCompilar={compilar} palavras={palavras} foco={foco} />
          )}
        </section>

        <section className="painel painel-saida">
          <nav className="abas" role="tablist">
            {ABAS.map((a) => (
              <button key={a} role="tab" aria-selected={aba === a} className={aba === a ? "ativa" : ""} onClick={() => setAba(a)}>
                {a}
                {a === "Erros" && res ? <em className={nErros ? "ruim" : "bom"}>{nErros}</em> : null}
              </button>
            ))}
          </nav>
          <div className="conteudo">
            {aba === "Como gravar" ? <ComoGravar nome={nome} /> : !res ? (
              <p className="vazio">Clique em “Compilar” para ver o resultado.</p>
            ) : (
              <>
                {aba === "Tokens" && <Tokens tokens={res.tokens} />}
                {aba === "AST" && <Arvore raiz={res.ast} />}
                {aba === "Erros" && <Erros erros={res.erros} aoClicar={(e) => setFoco({ ...e, n: Date.now() })} />}
                {aba === "C++" && (res.cpp ? (
                  <div className="cpp">
                    <div className="barra">
                      <button onClick={copiar}>{copiado ? "Copiado ✓" : "Copiar"}</button>
                      <button onClick={baixar}>Baixar .ino</button>
                    </div>
                    <Editor modo="cpp" valor={res.cpp} />
                  </div>
                ) : <p className="vazio">Sem C++: corrija os erros primeiro.</p>)}
                {aba === "Métricas" && <Metricas m={res.metricas} />}
              </>
            )}
          </div>
        </section>
      </main>
      <footer>
        <span>Tupã · <a href="https://github.com/mlutegar/compilador-project/blob/main/LICENSE" target="_blank" rel="noreferrer">Licença MIT</a> · Linguagens Formais e Compiladores, IBMEC</span>
        <span>{AUTORES} · <a href="https://github.com/mlutegar/compilador-project" target="_blank" rel="noreferrer">GitHub</a></span>
      </footer>
    </div>
  );
}

function ComoGravar({ nome }) {
  const base = (nome || "programa").replace(/\.[^.]+$/, "");
  return (
    <div className="gravar">
      <ol>
        <li>Compile e clique em <b>Baixar .ino</b> (o arquivo sai como <code>{base}.ino</code>).</li>
        <li>Abra o arquivo na <b>Arduino IDE</b> e aceite criar a pasta <code>{base}</code>.</li>
        <li>Placa <b>ESP32 Wrover Module</b> e instale a biblioteca <b>MFRC522</b> (GithubCommunity).</li>
        <li>Clique em <b>Upload</b>. Se travar em “Connecting…”, segure o botão <b>BOOT</b> da placa.</li>
        <li>Abra o <b>Monitor Serial</b> em <b>115200</b> baud e aproxime a tag.</li>
      </ol>
      <h3>Pinagem (ESP32-WROVER)</h3>
      <div className="tabela-wrap">
        <table>
          <thead><tr><th>Componente</th><th>Pino</th></tr></thead>
          <tbody>{PINOS.map(([c, p]) => <tr key={c}><td>{c}</td><td><code>{p}</code></td></tr>)}</tbody>
        </table>
      </div>
    </div>
  );
}

function Tokens({ tokens }) {
  if (!tokens.length) return <p className="vazio">Nenhum token (erro léxico).</p>;
  return (
    <div className="tabela-wrap">
      <table>
        <thead><tr><th>#</th><th>Tipo</th><th>Lexema</th><th>Linha</th><th>Coluna</th></tr></thead>
        <tbody>
          {tokens.map((t, i) => (
            <tr key={i}>
              <td>{i + 1}</td>
              <td className="tk">{t.tipo}</td>
              <td><code>{t.lexema === "" ? "∅" : t.lexema}</code></td>
              <td>{t.linha}</td>
              <td>{t.coluna}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Erros({ erros, aoClicar }) {
  const [tabela, setTabela] = useState(null);
  useEffect(() => {
    fetch("/api/erros").then((r) => r.json()).then((d) => setTabela(d.erros)).catch(() => setTabela([]));
  }, []);
  return (
    <div>
      {!erros.length && <p className="ok">✓ Nenhum erro.</p>}
      {erros.map((e, i) => (
        <button key={i} className="erro" onClick={() => aoClicar(e)} title="Ir para a linha no editor">
          {e.codigo && <span className="selo-codigo">{e.codigo}</span>}
          <pre>{e.texto}</pre>
        </button>
      ))}
      {erros.length > 0 && <p className="dica">Clique no erro para ir à linha no editor.</p>}
      <details className="tabela-erros">
        <summary>Tabela de erros ({tabela ? tabela.length : "..."} códigos)</summary>
        {tabela && (
          <table>
            <thead><tr><th>Código</th><th>Fase</th><th>Mensagem</th><th>Como corrigir</th></tr></thead>
            <tbody>
              {tabela.map((t) => (
                <tr key={t.codigo} className={erros.some((e) => e.codigo === t.codigo) ? "atual" : ""}>
                  <td><b>{t.codigo}</b></td>
                  <td>{t.fase}</td>
                  <td><code>{t.mensagem}</code></td>
                  <td>{t.correcao}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </details>
    </div>
  );
}

function Metricas({ m }) {
  if (!m) return <p className="vazio">Métricas aparecem quando a compilação tem sucesso.</p>;
  const maior = Math.max(m.cpp_codigo, m.tupa_codigo);
  return (
    <div className="metricas">
      <div className="cartoes">
        <div className="cartao"><b className="laranja">{m.tupa_codigo}</b><span>linhas de código Tupã</span><small>{m.tupa_total} no arquivo</small></div>
        <div className="cartao"><b className="verde">{m.cpp_codigo}</b><span>linhas de código C++</span><small>{m.cpp_total} no .ino</small></div>
        <div className="cartao destaque"><b>{m.razao_codigo}×</b><span>mais código em C++</span><small>{m.razao_total}× contando todas as linhas</small></div>
      </div>
      <div className="barras">
        <div><label>Tupã</label><i style={{ width: `${(m.tupa_codigo / maior) * 100}%`, background: "var(--laranja)" }} /><span>{m.tupa_codigo}</span></div>
        <div><label>C++</label><i style={{ width: `${(m.cpp_codigo / maior) * 100}%`, background: "var(--verde)" }} /><span>{m.cpp_codigo}</span></div>
      </div>
      <p className="frase"><b>Cada linha de Tupã gera {m.razao_codigo} linhas de C++.</b> {Math.round((1 - m.tupa_codigo / m.cpp_codigo) * 100)}% escrito pelo compilador.</p>
      <p className="dica">Isso é o trabalho que o compilador faz; contra o C++ escrito à mão, o ganho é menor (veja docs/metricas.md).</p>
      <p className="dica">Linhas de código = não vazias e sem comentário puro. Valores reais deste programa, medidos na compilação.</p>
    </div>
  );
}
