import type { RespostaOtimizacao } from "../types";
import { formatarMoeda, formatarPct } from "../formatters";

interface MathExplainerProps {
  dados: RespostaOtimizacao;
}

export function MathExplainer({ dados }: MathExplainerProps) {
  const { comparativo, monte_carlo, caminhos_dijkstra } = dados;

  return (
    <div className="explainer-grid">
      <div className="panel-card">
        <span className="step-badge cyan">Etapa 1 • Teoria de Grafos</span>
        <h3>Caminhos Mínimos com Algoritmo de Dijkstra</h3>
        <p className="readable-copy">
          Em vez de olhar só para ligações diretas entre fábrica e cliente, a
          malha é tratada como um <strong>grafo ponderado</strong>: cada local é
          um ponto (vértice) e cada estrada é uma ligação com peso de custo e
          tempo.
        </p>
        <p className="readable-copy">
          O <strong>Algoritmo de Dijkstra</strong> varre a rede usando fila de
          prioridade para descobrir se passar por um hub intermediário sai mais
          barato do que ir direto. Quando a rota mais barata ultrapassa o prazo
          do cliente, o motor também levanta alternativas rápidas dentro do
          limite de horas.
        </p>
        <div className="mini-stat-box">
          <span>Pares CD → Cliente mapeados nesta malha</span>
          <strong>{caminhos_dijkstra.length} rotas mínimas calculadas</strong>
        </div>
      </div>

      <div className="panel-card">
        <span className="step-badge emerald">Etapa 2 • Otimização Matemática</span>
        <h3>Alocação Ótima com Programação Linear</h3>
        <p className="readable-copy">
          Saber o menor caminho isolado não basta, porque vários clientes
          disputam o estoque dos mesmos Centros de Distribuição e o limite das
          mesmas estradas.
        </p>
        <p className="readable-copy">
          Por isso montamos um modelo de <strong>Programação Linear</strong>{" "}
          resolvido pelo método <em>HiGHS</em> (SciPy). Ele decide exatamente
          quantas toneladas saem de cada CD por cada caminho para{" "}
          <strong>minimizar o custo total</strong> respeitando ao mesmo tempo:
        </p>
        <ul className="clean-list">
          <li>100% da demanda pedida por cada cliente;</li>
          <li>Limite máximo de estoque/expedição de cada CD;</li>
          <li>Capacidade física de cada trecho da estrada;</li>
          <li>Prazo máximo de entrega (SLA em horas) de cada destino.</li>
        </ul>
        <div className="mini-stat-box">
          <span>Dimensão do problema resolvido agora</span>
          <strong>
            {comparativo.total_variaveis_pl} variáveis •{" "}
            {comparativo.total_restricoes_pl} restrições ({comparativo.status_solver})
          </strong>
        </div>
      </div>

      <div className="panel-card">
        <span className="step-badge violet">Etapa 3 • Decisão sob Incerteza</span>
        <h3>Simulação de Monte Carlo e Risco de Atraso</h3>
        <p className="readable-copy">
          Na operação real, os pedidos variam toda semana e o trânsito sofre
          atrasos. Um plano que deixa um CD em 100% de ocupação parece bom no
          papel, mas quebra no primeiro pico de demanda.
        </p>
        <p className="readable-copy">
          A <strong>Simulação de Monte Carlo</strong> sorteia{" "}
          <strong>{monte_carlo.simulacoes.toLocaleString("pt-BR")}</strong>{" "}
          cenários diferentes variando a demanda dos clientes e o tempo de
          estrada. Em cada rodada, medimos quanto o custo sobe e quantas
          entregas estouram o prazo.
        </p>
        <div className="mini-stat-box">
          <span>Proteção em cenário crítico (Percentil P95)</span>
          <strong>
            De {formatarMoeda(monte_carlo.antes.p95)} para{" "}
            {formatarMoeda(monte_carlo.otimizado.p95)} (risco de atraso:{" "}
            {formatarPct(monte_carlo.otimizado.risco_atraso_pct)})
          </strong>
        </div>
      </div>
    </div>
  );
}
