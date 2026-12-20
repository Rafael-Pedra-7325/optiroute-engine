export type TipoNo = "cd" | "hub" | "cliente";

export interface NoMalha {
  id: string;
  nome: string;
  tipo: TipoNo;
  capacidade: number;
  demanda: number;
  prazo_max_horas: number;
  variacao_demanda_pct: number;
  x?: number | null;
  y?: number | null;
}

export interface RotaMalha {
  id?: string | null;
  origem: string;
  destino: string;
  custo_unitario: number;
  tempo_horas: number;
  capacidade_rota: number;
  mao_dupla: boolean;
}

export interface ConfigMonteCarlo {
  simulacoes: number;
  incerteza_transito_pct: number;
  fator_frete_emergencia: number;
  semente?: number | null;
}

export interface PedidoOtimizacao {
  nome_cenario: string;
  descricao?: string | null;
  nos: NoMalha[];
  rotas: RotaMalha[];
  monte_carlo: ConfigMonteCarlo;
}

export interface CaminhoDijkstra {
  origem_id: string;
  origem_nome: string;
  destino_id: string;
  destino_nome: string;
  custo_unitario_total: number;
  tempo_total_horas: number;
  caminho_ids: string[];
  caminho_nomes: string[];
  rotas_ids: string[];
  gargalo_capacidade: number;
  dentro_do_prazo: boolean;
  modo: string;
}

export interface ItemAlocacao {
  origem_id: string;
  origem_nome: string;
  destino_id: string;
  destino_nome: string;
  volume: number;
  custo_unitario: number;
  custo_total: number;
  tempo_horas: number;
  prazo_max_horas: number;
  dentro_do_prazo: boolean;
  caminho_ids: string[];
  rotas_ids: string[];
  caminho_texto: string;
  emergencia: boolean;
}

export interface UsoCapacidadeCD {
  cd_id: string;
  cd_nome: string;
  capacidade: number;
  volume_enviado: number;
  uso_pct: number;
}

export interface ResultadoPlano {
  nome_metodo: string;
  custo_total: number;
  volume_total_atendido: number;
  volume_emergencia: number;
  tempo_medio_horas: number;
  entregas_no_prazo_pct: number;
  alocacoes: ItemAlocacao[];
  uso_cds: UsoCapacidadeCD[];
  fluxo_por_aresta: Record<string, number>;
}

export interface EstatisticaDescritiva {
  media: number;
  mediana: number;
  desvio_padrao: number;
  coeficiente_variacao_pct: number;
  minimo: number;
  maximo: number;
  p5: number;
  p25: number;
  p75: number;
  p90: number;
  p95: number;
  iqr: number;
  risco_atraso_pct: number;
  risco_emergencia_pct: number;
}

export interface RiscoCliente {
  cliente_id: string;
  cliente_nome: string;
  demanda_base: number;
  prazo_max_horas: number;
  tempo_antes_horas: number;
  tempo_otimizado_horas: number;
  risco_atraso_antes_pct: number;
  risco_atraso_otimizado_pct: number;
}

export interface HistogramaMonteCarlo {
  faixas_labels: string[];
  centros_custo: number[];
  frequencia_antes: number[];
  frequencia_otimizado: number[];
}

export interface ResultadoMonteCarlo {
  simulacoes: number;
  antes: EstatisticaDescritiva;
  otimizado: EstatisticaDescritiva;
  histograma: HistogramaMonteCarlo;
  risco_por_cliente: RiscoCliente[];
}

export interface ResumoComparativo {
  economia_reais: number;
  economia_pct: number;
  reducao_risco_atraso_pontos: number;
  reducao_tempo_horas: number;
  economia_cenario_critico_p95: number;
  total_variaveis_pl: number;
  total_restricoes_pl: number;
  status_solver: string;
  tempo_execucao_ms: number;
  avisos: string[];
}

export interface RespostaOtimizacao {
  nome_cenario: string;
  nos: NoMalha[];
  rotas: RotaMalha[];
  caminhos_dijkstra: CaminhoDijkstra[];
  antes: ResultadoPlano;
  otimizado: ResultadoPlano;
  monte_carlo: ResultadoMonteCarlo;
  comparativo: ResumoComparativo;
}
