import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  type ChartOptions,
} from "chart.js";
import { Bar, Line } from "react-chartjs-2";
import type { RespostaOtimizacao } from "../types";
import { formatarMoeda, formatarPct } from "../formatters";

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

interface ComparisonChartsProps {
  dados: RespostaOtimizacao;
}

const corTexto = "#cbd5e1";
const corGrade = "rgba(148, 163, 184, 0.1)";

export function ComparisonCharts({ dados }: ComparisonChartsProps) {
  const { monte_carlo, antes, otimizado } = dados;

  // 1. Distribuição Estatística dos Custos (Simulação de Monte Carlo)
  const dadosDistribuicao = {
    labels: monte_carlo.histograma.faixas_labels,
    datasets: [
      {
        label: "Otimizado (Programação Linear)",
        data: monte_carlo.histograma.frequencia_otimizado,
        borderColor: "#10b981",
        backgroundColor: "rgba(16, 185, 129, 0.24)",
        borderWidth: 2.5,
        pointRadius: 2.5,
        pointHoverRadius: 5,
        tension: 0.36,
        fill: true,
      },
      {
        label: "Antes (Heurística Simples)",
        data: monte_carlo.histograma.frequencia_antes,
        borderColor: "#f59e0b",
        backgroundColor: "rgba(245, 158, 11, 0.18)",
        borderWidth: 2.5,
        pointRadius: 2.5,
        pointHoverRadius: 5,
        tension: 0.36,
        fill: true,
      },
    ],
  };

  const opcoesDistribuicao: ChartOptions<"line"> = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: {
        position: "top",
        labels: { color: corTexto, usePointStyle: true, boxWidth: 10 },
      },
      tooltip: {
        backgroundColor: "#0f172a",
        borderColor: "rgba(148, 163, 184, 0.25)",
        borderWidth: 1,
        callbacks: {
          label: (ctx) => {
            const qtd = Number(ctx.parsed.y ?? 0);
            const pct = ((qtd / monte_carlo.simulacoes) * 100).toFixed(1);
            return `${ctx.dataset.label}: ${qtd} cenários (${pct}%)`;
          },
        },
      },
    },
    scales: {
      x: {
        ticks: { color: "#94a3b8", maxRotation: 35, font: { size: 11 } },
        grid: { display: false },
      },
      y: {
        ticks: { color: "#94a3b8", font: { size: 11 } },
        grid: { color: corGrade },
        title: {
          display: true,
          text: "Frequência de cenários",
          color: "#94a3b8",
          font: { size: 11 },
        },
      },
    },
  };

  // 2. Uso de Capacidade dos Centros de Distribuição (%)
  const labelsCDs = otimizado.uso_cds.map((cd) => cd.cd_nome.replace(" (SP)", "").replace(" (MG)", "").replace(" (RJ)", ""));
  const mapaUsoAntes = new Map(antes.uso_cds.map((u) => [u.cd_id, u.uso_pct]));

  const dadosCapacidade = {
    labels: labelsCDs,
    datasets: [
      {
        label: "Antes (%)",
        data: otimizado.uso_cds.map((cd) => mapaUsoAntes.get(cd.cd_id) ?? 0),
        backgroundColor: "rgba(245, 158, 11, 0.72)",
        borderColor: "#f59e0b",
        borderWidth: 1.5,
        borderRadius: 6,
      },
      {
        label: "Otimizado (%)",
        data: otimizado.uso_cds.map((cd) => cd.uso_pct),
        backgroundColor: "rgba(6, 182, 212, 0.75)",
        borderColor: "#06b6d4",
        borderWidth: 1.5,
        borderRadius: 6,
      },
    ],
  };

  const opcoesCapacidade: ChartOptions<"bar"> = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: "top",
        labels: { color: corTexto, usePointStyle: true, boxWidth: 10 },
      },
      tooltip: {
        backgroundColor: "#0f172a",
        borderColor: "rgba(148, 163, 184, 0.25)",
        borderWidth: 1,
        callbacks: {
          label: (ctx) =>
            `${ctx.dataset.label}: ${formatarPct(Number(ctx.parsed.y ?? 0))} da capacidade`,
        },
      },
    },
    scales: {
      x: {
        ticks: { color: "#cbd5e1", font: { size: 11 } },
        grid: { display: false },
      },
      y: {
        min: 0,
        max: 110,
        ticks: {
          color: "#94a3b8",
          callback: (val) => `${val}%`,
          font: { size: 11 },
        },
        grid: { color: corGrade },
      },
    },
  };

  // 3. Risco de Atraso por Destino (%) na Simulação de Monte Carlo
  const dadosRiscoClientes = {
    labels: monte_carlo.risco_por_cliente.map((c) => c.cliente_nome),
    datasets: [
      {
        label: "Risco Antes (%)",
        data: monte_carlo.risco_por_cliente.map((c) => c.risco_atraso_antes_pct),
        backgroundColor: "rgba(244, 63, 94, 0.72)",
        borderColor: "#f43f5e",
        borderWidth: 1.5,
        borderRadius: 6,
      },
      {
        label: "Risco Otimizado (%)",
        data: monte_carlo.risco_por_cliente.map(
          (c) => c.risco_atraso_otimizado_pct
        ),
        backgroundColor: "rgba(16, 185, 129, 0.78)",
        borderColor: "#10b981",
        borderWidth: 1.5,
        borderRadius: 6,
      },
    ],
  };

  const opcoesRiscoClientes: ChartOptions<"bar"> = {
    indexAxis: "y",
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: "top",
        labels: { color: corTexto, usePointStyle: true, boxWidth: 10 },
      },
      tooltip: {
        backgroundColor: "#0f172a",
        borderColor: "rgba(148, 163, 184, 0.25)",
        borderWidth: 1,
        callbacks: {
          label: (ctx) =>
            `${ctx.dataset.label}: ${formatarPct(Number(ctx.parsed.x ?? 0))} de chance de atrasar`,
        },
      },
    },
    scales: {
      x: {
        min: 0,
        suggestedMax: 60,
        ticks: {
          color: "#94a3b8",
          callback: (val) => `${val}%`,
          font: { size: 11 },
        },
        grid: { color: corGrade },
      },
      y: {
        ticks: { color: "#cbd5e1", font: { size: 11 } },
        grid: { display: false },
      },
    },
  };

  return (
    <div className="charts-section">
      {/* Gráfico principal em destaque: Monte Carlo */}
      <div className="panel-card">
        <div className="panel-header">
          <div>
            <span className="eyebrow">
              Simulação de Monte Carlo ({monte_carlo.simulacoes.toLocaleString("pt-BR")}{" "}
              cenários com variação de demanda)
            </span>
            <h3>Distribuição Estatística dos Custos</h3>
          </div>
          <div className="chart-kpi-pills">
            <span className="mini-pill emerald">
              Média Otimizada: {formatarMoeda(monte_carlo.otimizado.media)}
            </span>
            <span className="mini-pill amber">
              Média Antes: {formatarMoeda(monte_carlo.antes.media)}
            </span>
          </div>
        </div>
        <div className="chart-box-lg">
          <Line data={dadosDistribuicao} options={opcoesDistribuicao} />
        </div>
      </div>

      {/* Dupla inferior: Uso de Capacidade e Risco de Atraso */}
      <div className="charts-grid-two">
        <div className="panel-card">
          <div className="panel-header">
            <div>
              <span className="eyebrow">Equilíbrio de Estoque</span>
              <h3>Uso de Capacidade nos CDs</h3>
            </div>
          </div>
          <div className="chart-box-md">
            <Bar data={dadosCapacidade} options={opcoesCapacidade} />
          </div>
        </div>

        <div className="panel-card">
          <div className="panel-header">
            <div>
              <span className="eyebrow">Confiabilidade de Prazo (SLA)</span>
              <h3>Chance de Atraso por Cliente</h3>
            </div>
          </div>
          <div className="chart-box-md">
            <Bar data={dadosRiscoClientes} options={opcoesRiscoClientes} />
          </div>
        </div>
      </div>
    </div>
  );
}
