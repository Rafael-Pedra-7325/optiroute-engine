import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  Network,
  Play,
  ShieldCheck,
  Sliders,
  TrendingDown,
  Upload,
} from "lucide-react";
import {
  baixarCSVAtual,
  buscarCenariosProntos,
  enviarArquivoCSV,
  rodarOtimizacao,
} from "./api";
import { ComparisonCharts } from "./components/ComparisonCharts";
import { MathExplainer } from "./components/MathExplainer";
import { NetworkEditor } from "./components/NetworkEditor";
import { NetworkGraph } from "./components/NetworkGraph";
import { formatarMoeda, formatarNumero, formatarPct } from "./formatters";
import type { PedidoOtimizacao, RespostaOtimizacao } from "./types";

type AbaAtiva = "painel" | "editor" | "matematica";

export default function App() {
  const [cenarios, setCenarios] = useState<Record<string, PedidoOtimizacao>>({});
  const [cenarioIdAtivo, setCenarioIdAtivo] = useState<string>(
    "malha-industrial-sudeste-sul"
  );
  const [pedidoAtual, setPedidoAtual] = useState<PedidoOtimizacao | null>(null);
  const [resultado, setResultado] = useState<RespostaOtimizacao | null>(null);
  const [aba, setAba] = useState<AbaAtiva>("painel");
  const [verTabelaPlano, setVerTabelaPlano] = useState<"otimizado" | "antes">(
    "otimizado"
  );
  const [carregando, setCarregando] = useState<boolean>(true);
  const [erro, setErro] = useState<string | null>(null);
  const inputTopoCsvRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let cancelado = false;
    async function iniciar() {
      try {
        setCarregando(true);
        setErro(null);
        const lista = await buscarCenariosProntos();
        if (cancelado) return;
        setCenarios(lista);

        const chaveInicial = lista["malha-industrial-sudeste-sul"]
          ? "malha-industrial-sudeste-sul"
          : Object.keys(lista)[0];

        if (chaveInicial && lista[chaveInicial]) {
          setCenarioIdAtivo(chaveInicial);
          const inicial = structuredClone(lista[chaveInicial]);
          setPedidoAtual(inicial);
          const res = await rodarOtimizacao(inicial);
          if (!cancelado) setResultado(res);
        }
      } catch (e) {
        if (!cancelado) {
          setErro(
            e instanceof Error
              ? e.message
              : "Falha ao carregar dados iniciais do servidor."
          );
        }
      } finally {
        if (!cancelado) setCarregando(false);
      }
    }
    iniciar();
    return () => {
      cancelado = true;
    };
  }, []);

  async function selecionarCenario(id: string) {
    const base = cenarios[id];
    if (!base) return;
    const copia = structuredClone(base);
    setCenarioIdAtivo(id);
    setPedidoAtual(copia);
    setErro(null);
    setCarregando(true);
    try {
      const res = await rodarOtimizacao(copia);
      setResultado(res);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Erro ao otimizar cenário.");
    } finally {
      setCarregando(false);
    }
  }

  async function executarCalculoAtual() {
    if (!pedidoAtual) return;
    setErro(null);
    setCarregando(true);
    try {
      const res = await rodarOtimizacao(pedidoAtual);
      setResultado(res);
      setAba("painel");
    } catch (e) {
      setErro(
        e instanceof Error
          ? e.message
          : "Não foi possível otimizar a malha informada."
      );
    } finally {
      setCarregando(false);
    }
  }

  async function tratarUploadCSV(arquivo: File) {
    setErro(null);
    setCarregando(true);
    try {
      const res = await enviarArquivoCSV(arquivo);
      setResultado(res);
      setCenarioIdAtivo("personalizado");
      setPedidoAtual({
        nome_cenario: res.nome_cenario,
        descricao: "Malha importada via arquivo CSV.",
        nos: res.nos,
        rotas: res.rotas,
        monte_carlo: pedidoAtual?.monte_carlo ?? {
          simulacoes: 2000,
          incerteza_transito_pct: 12,
          fator_frete_emergencia: 1.85,
          semente: 42,
        },
      });
      setAba("painel");
    } catch (e) {
      setErro(
        e instanceof Error ? e.message : "Erro ao processar o arquivo CSV."
      );
    } finally {
      setCarregando(false);
    }
  }

  async function tratarDownloadCSV() {
    if (!pedidoAtual) return;
    try {
      await baixarCSVAtual(pedidoAtual);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Falha ao exportar CSV.");
    }
  }

  const planoExibido =
    resultado &&
    (verTabelaPlano === "otimizado" ? resultado.otimizado : resultado.antes);

  return (
    <div className="app-shell">
      {/* Cabeçalho Principal */}
      <header className="topbar">
        <div className="brand-block">
          <div className="brand-logo">
            <Network size={22} />
          </div>
          <div>
            <div className="brand-title-row">
              <h1>OptiRoute Engine</h1>
              <span className="tech-tag">PL • Dijkstra • Monte Carlo</span>
            </div>
            <p className="brand-subtitle">
              Otimização logística de rotas, alocação de capacidade e simulação
              de risco sob variação de demanda
            </p>
          </div>
        </div>

        <div className="topbar-actions">
          <input
            ref={inputTopoCsvRef}
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(e) => {
              const arq = e.target.files?.[0];
              if (arq) tratarUploadCSV(arq);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            className="btn-secondary"
            onClick={() => inputTopoCsvRef.current?.click()}
            disabled={carregando}
          >
            <Upload size={15} />
            Importar CSV
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={tratarDownloadCSV}
            disabled={!pedidoAtual}
          >
            <Download size={15} />
            Modelo CSV
          </button>
          <button
            type="button"
            className="btn-primary"
            onClick={executarCalculoAtual}
            disabled={carregando || !pedidoAtual}
          >
            <Play size={15} />
            {carregando ? "Otimizando..." : "Recalcular"}
          </button>
        </div>
      </header>

      {/* Seletor de Cenários e Navegação de Abas */}
      <section className="control-ribbon">
        <div className="scenario-pills">
          <span className="ribbon-label">Cenários de Teste:</span>
          {Object.entries(cenarios).map(([id, cen]) => (
            <button
              key={id}
              type="button"
              className={`scenario-pill ${
                cenarioIdAtivo === id ? "selected" : ""
              }`}
              onClick={() => selecionarCenario(id)}
            >
              {cen.nome_cenario.split(" (")[0]}
            </button>
          ))}
          {cenarioIdAtivo === "personalizado" && (
            <span className="scenario-pill selected">
              {pedidoAtual?.nome_cenario || "CSV Personalizado"}
            </span>
          )}
        </div>

        <nav className="main-tabs" aria-label="Seções principais">
          <button
            type="button"
            className={aba === "painel" ? "active" : ""}
            onClick={() => setAba("painel")}
          >
            <BarChart3 size={16} />
            Painel Comparativo
          </button>
          <button
            type="button"
            className={aba === "editor" ? "active" : ""}
            onClick={() => setAba("editor")}
          >
            <Sliders size={16} />
            Editar Dados / CSV
          </button>
          <button
            type="button"
            className={aba === "matematica" ? "active" : ""}
            onClick={() => setAba("matematica")}
          >
            <BookOpen size={16} />
            Como Funciona
          </button>
        </nav>
      </section>

      {/* Alertas de erro ou avisos de gargalo */}
      {erro && (
        <div className="alert-banner error">
          <AlertTriangle size={18} />
          <span>{erro}</span>
        </div>
      )}

      {resultado && resultado.comparativo.avisos.length > 0 && (
        <div className="alert-banner warning">
          <AlertTriangle size={18} />
          <div>
            {resultado.comparativo.avisos.map((av, i) => (
              <p key={i}>{av}</p>
            ))}
          </div>
        </div>
      )}

      {/* Indicadores Executivos (KPIs Antes vs Otimizado) */}
      {resultado && (
        <section className="kpi-grid">
          <div className="kpi-card highlight-emerald">
            <div className="kpi-top">
              <span>Custo Logístico Otimizado</span>
              <TrendingDown size={18} className="emerald-text" />
            </div>
            <div className="kpi-value">
              {formatarMoeda(resultado.otimizado.custo_total)}
            </div>
            <div className="kpi-sub">
              <span className="badge-gain">
                -{formatarPct(resultado.comparativo.economia_pct)} (
                {formatarMoeda(resultado.comparativo.economia_reais)} poupados)
              </span>
              <small>Antes: {formatarMoeda(resultado.antes.custo_total)}</small>
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-top">
              <span>Risco de Atraso (Monte Carlo)</span>
              <ShieldCheck size={18} className="cyan-text" />
            </div>
            <div className="kpi-value">
              {formatarPct(resultado.monte_carlo.otimizado.risco_atraso_pct)}
            </div>
            <div className="kpi-sub">
              <span className="cyan-text">
                Antes:{" "}
                {formatarPct(resultado.monte_carlo.antes.risco_atraso_pct)} de
                risco
              </span>
              <small>
                {resultado.monte_carlo.simulacoes.toLocaleString("pt-BR")}{" "}
                cenários simulados
              </small>
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-top">
              <span>Custo em Dia Crítico (P95)</span>
              <Activity size={18} className="violet-text" />
            </div>
            <div className="kpi-value">
              {formatarMoeda(resultado.monte_carlo.otimizado.p95)}
            </div>
            <div className="kpi-sub">
              <span className="emerald-text">
                Proteção de{" "}
                {formatarMoeda(
                  resultado.comparativo.economia_cenario_critico_p95
                )}
              </span>
              <small>
                P95 Antes: {formatarMoeda(resultado.monte_carlo.antes.p95)}
              </small>
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-top">
              <span>Tempo Médio & Solver PL</span>
              <Clock size={18} className="amber-text" />
            </div>
            <div className="kpi-value">
              {resultado.otimizado.tempo_medio_horas}h
            </div>
            <div className="kpi-sub">
              <span>
                {formatarPct(resultado.otimizado.entregas_no_prazo_pct, 0)} no
                prazo (Antes: {resultado.antes.tempo_medio_horas}h)
              </span>
              <small>
                Resolvido em {resultado.comparativo.tempo_execucao_ms} ms
              </small>
            </div>
          </div>
        </section>
      )}

      {/* Conteúdo da Aba Selecionada */}
      <main className="workspace-content">
        {!resultado && carregando && (
          <div className="loading-box">
            Calculando caminhos mínimos (Dijkstra), Programação Linear e
            Simulação de Monte Carlo...
          </div>
        )}

        {resultado && aba === "painel" && (
          <>
            <NetworkGraph
              nos={resultado.nos}
              rotas={resultado.rotas}
              antes={resultado.antes}
              otimizado={resultado.otimizado}
            />

            <ComparisonCharts dados={resultado} />

            {/* Tabela Comparativa de Alocações e Rotas */}
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">
                    Decisão de Transporte • Origem, Hub e Destino
                  </span>
                  <h3>Plano Detalhado de Entregas e Caminhos Escolhidos</h3>
                </div>
                <div className="segmented-control">
                  <button
                    type="button"
                    className={
                      verTabelaPlano === "otimizado" ? "active emerald" : ""
                    }
                    onClick={() => setVerTabelaPlano("otimizado")}
                  >
                    Ver Plano Otimizado ({resultado.otimizado.alocacoes.length})
                  </button>
                  <button
                    type="button"
                    className={verTabelaPlano === "antes" ? "active amber" : ""}
                    onClick={() => setVerTabelaPlano("antes")}
                  >
                    Ver Antes / Heurística ({resultado.antes.alocacoes.length})
                  </button>
                </div>
              </div>

              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Origem</th>
                      <th>Destino</th>
                      <th>Caminho Completo no Grafo (Dijkstra)</th>
                      <th className="num">Volume</th>
                      <th className="num">Custo Unit.</th>
                      <th className="num">Custo Total</th>
                      <th className="num">Tempo / Limite</th>
                      <th>Status SLA</th>
                    </tr>
                  </thead>
                  <tbody>
                    {planoExibido?.alocacoes.map((item, idx) => (
                      <tr key={idx}>
                        <td>
                          <strong>{item.origem_nome}</strong>
                        </td>
                        <td>{item.destino_nome}</td>
                        <td className="mono-path">{item.caminho_texto}</td>
                        <td className="num">
                          {formatarNumero(item.volume)} un.
                        </td>
                        <td className="num">
                          {formatarMoeda(item.custo_unitario, true)}
                        </td>
                        <td className="num strong-cell">
                          {formatarMoeda(item.custo_total)}
                        </td>
                        <td className="num">
                          {item.tempo_horas}h / {item.prazo_max_horas}h
                        </td>
                        <td>
                          {item.dentro_do_prazo ? (
                            <span className="status-pill ok">
                              <CheckCircle2 size={13} /> No prazo
                            </span>
                          ) : (
                            <span className="status-pill late">
                              <AlertTriangle size={13} /> Atraso
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Estatística Descritiva Completa da Simulação de Monte Carlo */}
            <div className="panel-card">
              <div className="panel-header">
                <div>
                  <span className="eyebrow">
                    Estatística Descritiva • Comportamento sob Variação de
                    Demanda
                  </span>
                  <h3>
                    Resumo Estatístico dos Custos (
                    {resultado.monte_carlo.simulacoes.toLocaleString("pt-BR")}{" "}
                    Simulações)
                  </h3>
                </div>
              </div>

              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Métrica Estatística</th>
                      <th className="num">Antes (Heurística)</th>
                      <th className="num">Otimizado (Prog. Linear)</th>
                      <th className="num">Diferença</th>
                      <th>O que isso significa na prática</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      {
                        nome: "Custo Médio Esperado",
                        a: resultado.monte_carlo.antes.media,
                        o: resultado.monte_carlo.otimizado.media,
                        tipo: "moeda",
                        desc: "Média de gasto somando dias calmos e dias de pico.",
                      },
                      {
                        nome: "Mediana (Percentil P50)",
                        a: resultado.monte_carlo.antes.mediana,
                        o: resultado.monte_carlo.otimizado.mediana,
                        tipo: "moeda",
                        desc: "Metade dos cenários custa menos que esse valor.",
                      },
                      {
                        nome: "Desvio Padrão",
                        a: resultado.monte_carlo.antes.desvio_padrao,
                        o: resultado.monte_carlo.otimizado.desvio_padrao,
                        tipo: "moeda",
                        desc: "Mede o tamanho da oscilação financeira da operação.",
                      },
                      {
                        nome: "Coeficiente de Variação (CV)",
                        a: resultado.monte_carlo.antes.coeficiente_variacao_pct,
                        o: resultado.monte_carlo.otimizado
                          .coeficiente_variacao_pct,
                        tipo: "pct",
                        desc: "Volatilidade relativa do custo em relação à média.",
                      },
                      {
                        nome: "Intervalo Interquartil (IQR: P75 - P25)",
                        a: resultado.monte_carlo.antes.iqr,
                        o: resultado.monte_carlo.otimizado.iqr,
                        tipo: "moeda",
                        desc: "Faixa onde se concentram os 50% cenários mais comuns.",
                      },
                      {
                        nome: "Cenário Otimista (P5)",
                        a: resultado.monte_carlo.antes.p5,
                        o: resultado.monte_carlo.otimizado.p5,
                        tipo: "moeda",
                        desc: "Custo em semanas de demanda abaixo do esperado.",
                      },
                      {
                        nome: "Cenário de Alerta (P90)",
                        a: resultado.monte_carlo.antes.p90,
                        o: resultado.monte_carlo.otimizado.p90,
                        tipo: "moeda",
                        desc: "Em 90% das vezes o custo não passa deste teto.",
                      },
                      {
                        nome: "Cenário Crítico (P95 — Risco Financeiro)",
                        a: resultado.monte_carlo.antes.p95,
                        o: resultado.monte_carlo.otimizado.p95,
                        tipo: "moeda",
                        desc: "Teto de gasto nos 5% piores picos de demanda.",
                      },
                      {
                        nome: "Chance de Acionar Frete Emergencial",
                        a: resultado.monte_carlo.antes.risco_emergencia_pct,
                        o: resultado.monte_carlo.otimizado.risco_emergencia_pct,
                        tipo: "pct",
                        desc: "Frequência em que algum CD ou rota estoura 100% da capacidade.",
                      },
                    ].map((linha, i) => {
                      const diff = linha.o - linha.a;
                      const textoA =
                        linha.tipo === "moeda"
                          ? formatarMoeda(linha.a)
                          : formatarPct(linha.a);
                      const textoO =
                        linha.tipo === "moeda"
                          ? formatarMoeda(linha.o)
                          : formatarPct(linha.o);
                      const textoDiff =
                        linha.tipo === "moeda"
                          ? `${diff <= 0 ? "" : "+"}${formatarMoeda(diff)}`
                          : `${diff <= 0 ? "" : "+"}${formatarPct(diff)} p.p.`;

                      return (
                        <tr key={i}>
                          <td>
                            <strong>{linha.nome}</strong>
                          </td>
                          <td className="num">{textoA}</td>
                          <td className="num strong-cell">{textoO}</td>
                          <td
                            className={`num ${
                              diff <= 0 ? "emerald-text" : "rose-text"
                            }`}
                          >
                            {textoDiff}
                          </td>
                          <td className="muted-cell">{linha.desc}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}

        {pedidoAtual && aba === "editor" && (
          <NetworkEditor
            pedido={pedidoAtual}
            onChangePedido={(novo) => {
              setCenarioIdAtivo("personalizado");
              setPedidoAtual(novo);
            }}
            onRodarOtimizacao={executarCalculoAtual}
            onUploadCSV={tratarUploadCSV}
            onExportarCSV={tratarDownloadCSV}
            carregando={carregando}
          />
        )}

        {resultado && aba === "matematica" && (
          <MathExplainer dados={resultado} />
        )}
      </main>

      <footer className="app-footer">
        <span>
          <strong>OptiRoute Engine</strong> • Python, FastAPI, Programação Linear
          (SciPy HiGHS), Dijkstra, Monte Carlo, React, TypeScript & Chart.js
        </span>
        <a href="/docs" target="_blank" rel="noreferrer">
          Documentação interativa da API (/docs)
        </a>
      </footer>
    </div>
  );
}
