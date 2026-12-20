import { useRef, useState } from "react";
import {
  Download,
  FileSpreadsheet,
  Play,
  Plus,
  Trash2,
  UploadCloud,
} from "lucide-react";
import type {
  NoMalha,
  PedidoOtimizacao,
  RotaMalha,
  TipoNo,
} from "../types";
import { formatarNumero } from "../formatters";

interface NetworkEditorProps {
  pedido: PedidoOtimizacao;
  onChangePedido: (novo: PedidoOtimizacao) => void;
  onRodarOtimizacao: () => void;
  onUploadCSV: (arquivo: File) => void;
  onExportarCSV: () => void;
  carregando: boolean;
}

export function NetworkEditor({
  pedido,
  onChangePedido,
  onRodarOtimizacao,
  onUploadCSV,
  onExportarCSV,
  carregando,
}: NetworkEditorProps) {
  const inputCsvRef = useRef<HTMLInputElement | null>(null);
  const [arrastando, setArrastando] = useState(false);

  const capacidadeTotal = pedido.nos
    .filter((n) => n.tipo === "cd")
    .reduce((soma, n) => soma + n.capacidade, 0);

  const demandaTotal = pedido.nos
    .filter((n) => n.tipo === "cliente")
    .reduce((soma, n) => soma + n.demanda, 0);

  function atualizarNo(idx: number, parcial: Partial<NoMalha>) {
    const novosNos = pedido.nos.map((no, i) => {
      if (i !== idx) return no;
      const atualizado = { ...no, ...parcial };
      if (parcial.tipo === "cd") {
        atualizado.demanda = 0;
        if (atualizado.capacidade <= 0) atualizado.capacidade = 400;
      } else if (parcial.tipo === "hub") {
        atualizado.capacidade = 0;
        atualizado.demanda = 0;
      } else if (parcial.tipo === "cliente") {
        atualizado.capacidade = 0;
        if (atualizado.demanda <= 0) atualizado.demanda = 250;
      }
      return atualizado;
    });
    onChangePedido({ ...pedido, nos: novosNos });
  }

  function adicionarNo(tipoPadrao: TipoNo = "cliente") {
    const sufixo = pedido.nos.length + 1;
    const prefixo =
      tipoPadrao === "cd" ? "CD" : tipoPadrao === "hub" ? "HUB" : "CLI";
    const novoId = `${prefixo}-${sufixo}`;
    const novoNo: NoMalha = {
      id: novoId,
      nome:
        tipoPadrao === "cd"
          ? `Novo CD ${sufixo}`
          : tipoPadrao === "hub"
          ? `Novo Hub ${sufixo}`
          : `Novo Cliente ${sufixo}`,
      tipo: tipoPadrao,
      capacidade: tipoPadrao === "cd" ? 500 : 0,
      demanda: tipoPadrao === "cliente" ? 250 : 0,
      prazo_max_horas: 20,
      variacao_demanda_pct: 15,
      x: null,
      y: null,
    };
    onChangePedido({ ...pedido, nos: [...pedido.nos, novoNo] });
  }

  function removerNo(idx: number) {
    const alvo = pedido.nos[idx];
    if (!alvo) return;
    const novosNos = pedido.nos.filter((_, i) => i !== idx);
    const novasRotas = pedido.rotas.filter(
      (r) => r.origem !== alvo.id && r.destino !== alvo.id
    );
    onChangePedido({ ...pedido, nos: novosNos, rotas: novasRotas });
  }

  function atualizarRota(idx: number, parcial: Partial<RotaMalha>) {
    const novasRotas = pedido.rotas.map((r, i) =>
      i === idx ? { ...r, ...parcial } : r
    );
    onChangePedido({ ...pedido, rotas: novasRotas });
  }

  function adicionarRota() {
    const origPadrao =
      pedido.nos.find((n) => n.tipo === "cd")?.id ?? pedido.nos[0]?.id ?? "";
    const destPadrao =
      pedido.nos.find((n) => n.tipo === "cliente")?.id ??
      pedido.nos[pedido.nos.length - 1]?.id ??
      "";

    const novaRota: RotaMalha = {
      id: `R${pedido.rotas.length + 1}`,
      origem: origPadrao,
      destino: destPadrao === origPadrao ? "" : destPadrao,
      custo_unitario: 110,
      tempo_horas: 10,
      capacidade_rota: 400,
      mao_dupla: false,
    };
    onChangePedido({ ...pedido, rotas: [...pedido.rotas, novaRota] });
  }

  function removerRota(idx: number) {
    onChangePedido({
      ...pedido,
      rotas: pedido.rotas.filter((_, i) => i !== idx),
    });
  }

  return (
    <div className="editor-layout">
      {/* Bloco de Importação / Exportação CSV */}
      <div className="panel-card csv-drop-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Planilha • Importação Rápida</span>
            <h3>Carregar ou Exportar Malha via CSV</h3>
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn-secondary"
              onClick={onExportarCSV}
            >
              <Download size={16} />
              Baixar CSV desta Malha
            </button>
          </div>
        </div>

        <div
          className={`dropzone ${arrastando ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setArrastando(true);
          }}
          onDragLeave={() => setArrastando(false)}
          onDrop={(e) => {
            e.preventDefault();
            setArrastando(false);
            const arq = e.dataTransfer.files?.[0];
            if (arq) onUploadCSV(arq);
          }}
          onClick={() => inputCsvRef.current?.click()}
        >
          <input
            ref={inputCsvRef}
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(e) => {
              const arq = e.target.files?.[0];
              if (arq) onUploadCSV(arq);
              e.target.value = "";
            }}
          />
          <UploadCloud size={28} className="drop-icon" />
          <div>
            <strong>Clique para escolher um arquivo .CSV</strong> ou arraste sua
            planilha aqui
            <p>
              Compatível com Excel em português (separado por vírgula ou ponto e
              vírgula). Você pode baixar o CSV atual acima, editar os valores e
              enviar de volta.
            </p>
          </div>
        </div>
      </div>

      {/* Barra resumo de equilíbrio Capacidade vs Demanda */}
      <div className="balance-strip">
        <div className="balance-metrics">
          <div>
            <span>Nome do Cenário</span>
            <input
              type="text"
              className="inline-title-input"
              value={pedido.nome_cenario}
              onChange={(e) =>
                onChangePedido({ ...pedido, nome_cenario: e.target.value })
              }
            />
          </div>
          <div>
            <span>Capacidade Total dos CDs</span>
            <strong className="cyan-text">
              {formatarNumero(capacidadeTotal)} un.
            </strong>
          </div>
          <div>
            <span>Demanda Total dos Clientes</span>
            <strong
              className={
                demandaTotal > capacidadeTotal ? "rose-text" : "emerald-text"
              }
            >
              {formatarNumero(demandaTotal)} un.
            </strong>
          </div>
          <div>
            <span>Folga da Rede</span>
            <strong>
              {capacidadeTotal >= demandaTotal
                ? `+${formatarNumero(capacidadeTotal - demandaTotal)} un.`
                : `Faltam ${formatarNumero(demandaTotal - capacidadeTotal)} un.`}
            </strong>
          </div>
        </div>

        <button
          type="button"
          className="btn-primary"
          onClick={onRodarOtimizacao}
          disabled={carregando}
        >
          <Play size={16} />
          {carregando ? "Calculando..." : "Aplicar e Recalcular"}
        </button>
      </div>

      {/* Cadastro de Pontos (CDs, Hubs e Clientes) */}
      <div className="panel-card">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Vértices do Grafo</span>
            <h3>Pontos da Rede (CDs, Hubs e Clientes)</h3>
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => adicionarNo("cd")}
            >
              <Plus size={15} /> Novo CD
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => adicionarNo("hub")}
            >
              <Plus size={15} /> Novo Hub
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => adicionarNo("cliente")}
            >
              <Plus size={15} /> Novo Cliente
            </button>
          </div>
        </div>

        <div className="table-scroll">
          <table className="data-table edit-table">
            <thead>
              <tr>
                <th>Código (ID)</th>
                <th>Nome do Local</th>
                <th>Tipo</th>
                <th>Capacidade (CD)</th>
                <th>Demanda (Cliente)</th>
                <th>Prazo Máx (h)</th>
                <th>Variação Demanda (%)</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {pedido.nos.map((no, idx) => (
                <tr key={idx}>
                  <td>
                    <input
                      type="text"
                      value={no.id}
                      onChange={(e) =>
                        atualizarNo(idx, { id: e.target.value.trim() })
                      }
                      className="w-code"
                    />
                  </td>
                  <td>
                    <input
                      type="text"
                      value={no.nome}
                      onChange={(e) =>
                        atualizarNo(idx, { nome: e.target.value })
                      }
                      className="w-name"
                    />
                  </td>
                  <td>
                    <select
                      value={no.tipo}
                      onChange={(e) =>
                        atualizarNo(idx, { tipo: e.target.value as TipoNo })
                      }
                    >
                      <option value="cd">CD (Origem)</option>
                      <option value="hub">Hub (Passagem)</option>
                      <option value="cliente">Cliente (Destino)</option>
                    </select>
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      disabled={no.tipo !== "cd"}
                      value={no.tipo === "cd" ? no.capacidade : 0}
                      onChange={(e) =>
                        atualizarNo(idx, {
                          capacidade: Number(e.target.value) || 0,
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      disabled={no.tipo !== "cliente"}
                      value={no.tipo === "cliente" ? no.demanda : 0}
                      onChange={(e) =>
                        atualizarNo(idx, {
                          demanda: Number(e.target.value) || 0,
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      step={0.5}
                      disabled={no.tipo !== "cliente"}
                      value={no.prazo_max_horas}
                      onChange={(e) =>
                        atualizarNo(idx, {
                          prazo_max_horas: Math.max(
                            1,
                            Number(e.target.value) || 1
                          ),
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      max={80}
                      disabled={no.tipo !== "cliente"}
                      value={no.variacao_demanda_pct}
                      onChange={(e) =>
                        atualizarNo(idx, {
                          variacao_demanda_pct: Math.max(
                            0,
                            Number(e.target.value) || 0
                          ),
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="icon-danger-btn"
                      title="Remover ponto"
                      onClick={() => removerNo(idx)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Cadastro de Rotas e Custos */}
      <div className="panel-card">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Arestas Ponderadas</span>
            <h3>Rotas, Custos Unitários e Tempos de Viagem</h3>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={adicionarRota}
          >
            <Plus size={15} /> Nova Rota
          </button>
        </div>

        <div className="table-scroll">
          <table className="data-table edit-table">
            <thead>
              <tr>
                <th>Origem</th>
                <th>Destino</th>
                <th>Custo (R$/un.)</th>
                <th>Tempo (horas)</th>
                <th>Limite da Rota</th>
                <th>Mão Dupla</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {pedido.rotas.map((rota, idx) => (
                <tr key={idx}>
                  <td>
                    <select
                      value={rota.origem}
                      onChange={(e) =>
                        atualizarRota(idx, { origem: e.target.value })
                      }
                    >
                      <option value="">Selecione...</option>
                      {pedido.nos.map((n) => (
                        <option key={n.id} value={n.id}>
                          {n.id} — {n.nome}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <select
                      value={rota.destino}
                      onChange={(e) =>
                        atualizarRota(idx, { destino: e.target.value })
                      }
                    >
                      <option value="">Selecione...</option>
                      {pedido.nos.map((n) => (
                        <option key={n.id} value={n.id}>
                          {n.id} — {n.nome}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      step={1}
                      value={rota.custo_unitario}
                      onChange={(e) =>
                        atualizarRota(idx, {
                          custo_unitario: Math.max(
                            0.1,
                            Number(e.target.value) || 0.1
                          ),
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0.5}
                      step={0.5}
                      value={rota.tempo_horas}
                      onChange={(e) =>
                        atualizarRota(idx, {
                          tempo_horas: Math.max(
                            0.5,
                            Number(e.target.value) || 0.5
                          ),
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      step={10}
                      value={rota.capacidade_rota}
                      onChange={(e) =>
                        atualizarRota(idx, {
                          capacidade_rota: Math.max(
                            1,
                            Number(e.target.value) || 1
                          ),
                        })
                      }
                      className="w-num"
                    />
                  </td>
                  <td className="center-cell">
                    <input
                      type="checkbox"
                      checked={rota.mao_dupla}
                      onChange={(e) =>
                        atualizarRota(idx, { mao_dupla: e.target.checked })
                      }
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="icon-danger-btn"
                      title="Remover rota"
                      onClick={() => removerRota(idx)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Configuração de Monte Carlo */}
      <div className="panel-card">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Parâmetros de Risco</span>
            <h3>Configuração da Simulação de Monte Carlo</h3>
          </div>
          <FileSpreadsheet size={18} className="muted-icon" />
        </div>

        <div className="mc-config-grid">
          <label className="field-block">
            <span>
              Quantidade de Cenários Simulados:{" "}
              <strong>
                {pedido.monte_carlo.simulacoes.toLocaleString("pt-BR")}
              </strong>
            </span>
            <input
              type="range"
              min={500}
              max={5000}
              step={250}
              value={pedido.monte_carlo.simulacoes}
              onChange={(e) =>
                onChangePedido({
                  ...pedido,
                  monte_carlo: {
                    ...pedido.monte_carlo,
                    simulacoes: Number(e.target.value),
                  },
                })
              }
            />
            <small>
              Mais rodadas deixam a estimativa de risco (P95) ainda mais estável.
            </small>
          </label>

          <label className="field-block">
            <span>
              Imprevistos de Estrada / Trânsito:{" "}
              <strong>{pedido.monte_carlo.incerteza_transito_pct}%</strong>
            </span>
            <input
              type="range"
              min={0}
              max={35}
              step={1}
              value={pedido.monte_carlo.incerteza_transito_pct}
              onChange={(e) =>
                onChangePedido({
                  ...pedido,
                  monte_carlo: {
                    ...pedido.monte_carlo,
                    incerteza_transito_pct: Number(e.target.value),
                  },
                })
              }
            />
            <small>
              Oscilação no tempo de viagem por trânsito, chuva ou fila em portos.
            </small>
          </label>

          <label className="field-block">
            <span>
              Multiplicador de Frete Emergencial:{" "}
              <strong>{pedido.monte_carlo.fator_frete_emergencia}x</strong>
            </span>
            <input
              type="range"
              min={1.2}
              max={3.0}
              step={0.05}
              value={pedido.monte_carlo.fator_frete_emergencia}
              onChange={(e) =>
                onChangePedido({
                  ...pedido,
                  monte_carlo: {
                    ...pedido.monte_carlo,
                    fator_frete_emergencia: Number(e.target.value),
                  },
                })
              }
            />
            <small>
              Quanto custa contratar caminhão extra de última hora se a demanda
              estourar a capacidade.
            </small>
          </label>
        </div>
      </div>
    </div>
  );
}
