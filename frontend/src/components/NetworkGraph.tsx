import { useState } from "react";
import type { NoMalha, ResultadoPlano, RotaMalha } from "../types";
import { formatarMoeda, formatarNumero } from "../formatters";

interface NetworkGraphProps {
  nos: NoMalha[];
  rotas: RotaMalha[];
  antes: ResultadoPlano;
  otimizado: ResultadoPlano;
}

type ModoMapa = "otimizado" | "antes" | "estrutura";

export function NetworkGraph({
  nos,
  rotas,
  antes,
  otimizado,
}: NetworkGraphProps) {
  const [modo, setModo] = useState<ModoMapa>("otimizado");
  const [noSelecionado, setNoSelecionado] = useState<string | null>(null);
  const [rotaHover, setRotaHover] = useState<string | null>(null);

  const largura = 860;
  const altura = 420;

  const mapaNos = new Map<string, { no: NoMalha; px: number; py: number }>();
  nos.forEach((no) => {
    const xPct = no.x ?? 50;
    const yPct = no.y ?? 50;
    const px = 70 + ((largura - 140) * xPct) / 100;
    const py = 44 + ((altura - 88) * yPct) / 100;
    mapaNos.set(no.id, { no, px, py });
  });

  const planoAtivo = modo === "antes" ? antes : otimizado;
  const fluxos = modo === "estrutura" ? {} : planoAtivo.fluxo_por_aresta;
  const maiorFluxo = Math.max(1, ...Object.values(fluxos));

  const corPrincipal =
    modo === "antes"
      ? "#f59e0b"
      : modo === "otimizado"
      ? "#10b981"
      : "#38bdf8";

  const rotaDestacadaObj = rotas.find((r) => r.id === rotaHover);
  const noDestacadoObj = nos.find((n) => n.id === noSelecionado);

  return (
    <div className="panel-card">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Teoria de Grafos • Caminhos de Dijkstra</span>
          <h3>Mapa Interativo da Malha Logística</h3>
        </div>
        <div className="segmented-control">
          <button
            type="button"
            className={modo === "otimizado" ? "active emerald" : ""}
            onClick={() => setModo("otimizado")}
          >
            Fluxo Otimizado
          </button>
          <button
            type="button"
            className={modo === "antes" ? "active amber" : ""}
            onClick={() => setModo("antes")}
          >
            Antes (Heurística)
          </button>
          <button
            type="button"
            className={modo === "estrutura" ? "active" : ""}
            onClick={() => setModo("estrutura")}
          >
            Todas as Rotas
          </button>
        </div>
      </div>

      <div className="graph-canvas-wrap">
        <svg
          viewBox={`0 0 ${largura} ${altura}`}
          className="network-svg"
          role="img"
          aria-label="Grafo ponderado da rede logística"
        >
          <defs>
            <marker
              id="arrow-emerald"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#10b981" />
            </marker>
            <marker
              id="arrow-amber"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#f59e0b" />
            </marker>
            <marker
              id="arrow-muted"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="5"
              markerHeight="5"
              orient="auto-start-reverse"
            >
              <path d="M 0 2 L 10 5 L 0 8 z" fill="rgba(148, 163, 184, 0.35)" />
            </marker>
          </defs>

          {/* Colunas guia discretas */}
          <text x={115} y={22} className="svg-col-label">
            CENTROS (CDs)
          </text>
          <text x={largura / 2} y={22} textAnchor="middle" className="svg-col-label">
            HUBS DE TRANSBORDO
          </text>
          <text x={largura - 115} y={22} textAnchor="end" className="svg-col-label">
            CLIENTES / DESTINOS
          </text>

          {/* Rotas / Arestas */}
          {rotas.map((rota, idx) => {
            const rid = rota.id || `R${idx + 1}`;
            const orig = mapaNos.get(rota.origem);
            const dest = mapaNos.get(rota.destino);
            if (!orig || !dest) return null;

            const volume = fluxos[rid] ?? 0;
            const ativa = modo === "estrutura" || volume > 0.1;
            const conectaSelecionado =
              !noSelecionado ||
              rota.origem === noSelecionado ||
              rota.destino === noSelecionado;

            const dx = dest.px - orig.px;
            const dy = dest.py - orig.py;
            const dist = Math.hypot(dx, dy) || 1;
            const recuoOrig = 22;
            const recuoDest = 26;
            const x1 = orig.px + (dx / dist) * recuoOrig;
            const y1 = orig.py + (dy / dist) * recuoOrig;
            const x2 = dest.px - (dx / dist) * recuoDest;
            const y2 = dest.py - (dy / dist) * recuoDest;

            // Leve curvatura para não sobrepor linhas longas diretas sobre hubs
            const ehSaltoLongo = Math.abs(dx) > 450;
            const curvatura = ehSaltoLongo ? (dy >= 0 ? -38 : 38) : 0;
            const cx = (x1 + x2) / 2;
            const cy = (y1 + y2) / 2 + curvatura;
            const caminhoD = `M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}`;

            const espessura =
              modo === "estrutura"
                ? 1.8
                : ativa
                ? 2.4 + (volume / maiorFluxo) * 4.4
                : 1.2;

            const opacidade = !conectaSelecionado
              ? 0.14
              : ativa
              ? modo === "estrutura"
                ? 0.55
                : 0.92
              : 0.16;

            const marcador = !ativa
              ? "url(#arrow-muted)"
              : modo === "antes"
              ? "url(#arrow-amber)"
              : modo === "otimizado"
              ? "url(#arrow-emerald)"
              : "url(#arrow-muted)";

            return (
              <g
                key={rid}
                onMouseEnter={() => setRotaHover(rid)}
                onMouseLeave={() => setRotaHover(null)}
                className="svg-edge-group"
              >
                {/* Linha invisível mais grossa para facilitar passar o mouse */}
                <path
                  d={caminhoD}
                  fill="none"
                  stroke="transparent"
                  strokeWidth={14}
                />
                <path
                  d={caminhoD}
                  fill="none"
                  stroke={ativa ? corPrincipal : "rgba(148, 163, 184, 0.35)"}
                  strokeWidth={rotaHover === rid ? espessura + 1.5 : espessura}
                  strokeOpacity={opacidade}
                  strokeDasharray={
                    ativa && modo !== "estrutura" ? "8 5" : undefined
                  }
                  className={
                    ativa && modo !== "estrutura" ? "animated-flow-line" : ""
                  }
                  markerEnd={marcador}
                />
                {ativa && conectaSelecionado && (
                  <g transform={`translate(${cx}, ${cy - 4})`}>
                    <rect
                      x={-38}
                      y={-10}
                      width={76}
                      height={18}
                      rx={5}
                      fill="rgba(7, 11, 20, 0.88)"
                      stroke={
                        rotaHover === rid
                          ? corPrincipal
                          : "rgba(148, 163, 184, 0.25)"
                      }
                      strokeWidth={1}
                    />
                    <text
                      x={0}
                      y={3}
                      textAnchor="middle"
                      className="svg-edge-badge"
                      fill={modo === "estrutura" ? "#cbd5e1" : corPrincipal}
                    >
                      {modo === "estrutura"
                        ? `R$${rota.custo_unitario} • ${rota.tempo_horas}h`
                        : `${formatarNumero(volume)} un.`}
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Nós da Rede */}
          {Array.from(mapaNos.values()).map(({ no, px, py }) => {
            const selecionado = noSelecionado === no.id;
            const corNo =
              no.tipo === "cd"
                ? "#38bdf8"
                : no.tipo === "hub"
                ? "#a78bfa"
                : "#34d399";

            const subtitulo =
              no.tipo === "cd"
                ? `Cap: ${formatarNumero(no.capacidade)}`
                : no.tipo === "cliente"
                ? `Dem: ${formatarNumero(no.demanda)} • ≤${no.prazo_max_horas}h`
                : "Transbordo";

            return (
              <g
                key={no.id}
                transform={`translate(${px}, ${py})`}
                className="svg-node-group"
                onClick={() =>
                  setNoSelecionado((atual) => (atual === no.id ? null : no.id))
                }
              >
                {selecionado && (
                  <circle
                    r={25}
                    fill="none"
                    stroke={corNo}
                    strokeWidth={2}
                    strokeDasharray="4 3"
                  />
                )}
                {no.tipo === "cd" ? (
                  <rect
                    x={-18}
                    y={-18}
                    width={36}
                    height={36}
                    rx={9}
                    fill="#0f172a"
                    stroke={corNo}
                    strokeWidth={2.4}
                  />
                ) : no.tipo === "hub" ? (
                  <polygon
                    points="0,-20 20,0 0,20 -20,0"
                    fill="#0f172a"
                    stroke={corNo}
                    strokeWidth={2.4}
                  />
                ) : (
                  <circle
                    r={18}
                    fill="#0f172a"
                    stroke={corNo}
                    strokeWidth={2.4}
                  />
                )}

                <text y={4} textAnchor="middle" className="svg-node-code">
                  {no.id.replace(/^(CD-|HUB-|CLI-|POR-)/, "")}
                </text>

                <text y={32} textAnchor="middle" className="svg-node-title">
                  {no.nome}
                </text>
                <text y={45} textAnchor="middle" className="svg-node-sub">
                  {subtitulo}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="graph-footer-bar">
        <div className="graph-legend">
          <span>
            <i className="dot cyan" /> Centro de Distribuição (CD)
          </span>
          <span>
            <i className="dot violet" /> Hub Intermediário
          </span>
          <span>
            <i className="dot emerald" /> Cliente / Destino
          </span>
        </div>

        <div className="graph-inspector">
          {rotaDestacadaObj ? (
            <span>
              Trecho <strong>{rotaDestacadaObj.origem}</strong> →{" "}
              <strong>{rotaDestacadaObj.destino}</strong>:{" "}
              {formatarMoeda(rotaDestacadaObj.custo_unitario, true)}/un. •{" "}
              {rotaDestacadaObj.tempo_horas}h • Limite{" "}
              {formatarNumero(rotaDestacadaObj.capacidade_rota)} un.
            </span>
          ) : noDestacadoObj ? (
            <span>
              Filtro ativo em <strong>{noDestacadoObj.nome}</strong> — clique
              novamente no ponto para mostrar toda a malha.
            </span>
          ) : (
            <span>
              Dica: passe o mouse nas rotas para ver custos ou clique em um ponto
              para isolar suas conexões.
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
