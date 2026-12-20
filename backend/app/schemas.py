from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


TipoNo = Literal["cd", "hub", "cliente"]


class NoMalha(BaseModel):
    """Representa um ponto da rede logística: CD, Hub intermediário ou Cliente."""

    id: str = Field(..., min_length=1, description="Código curto do ponto (ex: CD-SP)")
    nome: str = Field(..., min_length=1, description="Nome amigável do local")
    tipo: TipoNo = Field(..., description="Papel na malha: cd, hub ou cliente")
    capacidade: float = Field(default=0.0, ge=0.0, description="Limite de envio do CD")
    demanda: float = Field(default=0.0, ge=0.0, description="Volume pedido pelo cliente")
    prazo_max_horas: float = Field(
        default=48.0, gt=0.0, description="Tempo máximo aceito para entrega (SLA)"
    )
    variacao_demanda_pct: float = Field(
        default=15.0,
        ge=0.0,
        le=80.0,
        description="Variação esperada da demanda (%) na simulação de Monte Carlo",
    )
    x: Optional[float] = Field(default=None, description="Posição horizontal no mapa (0 a 100)")
    y: Optional[float] = Field(default=None, description="Posição vertical no mapa (0 a 100)")


class RotaMalha(BaseModel):
    """Representa uma ligação direta entre dois pontos do grafo ponderado."""

    id: Optional[str] = Field(default=None, description="Identificador da rota")
    origem: str = Field(..., min_length=1, description="ID do ponto de saída")
    destino: str = Field(..., min_length=1, description="ID do ponto de chegada")
    custo_unitario: float = Field(
        ..., gt=0.0, description="Custo em R$ por tonelada/unidade transportada"
    )
    tempo_horas: float = Field(..., gt=0.0, description="Tempo estimado de viagem em horas")
    capacidade_rota: float = Field(
        default=5000.0, gt=0.0, description="Limite máximo de carga neste trecho"
    )
    mao_dupla: bool = Field(
        default=False, description="Se verdadeiro, permite tráfego nos dois sentidos"
    )


class ConfigMonteCarlo(BaseModel):
    """Parâmetros para testar o plano sob variação de demanda e trânsito."""

    simulacoes: int = Field(default=2000, ge=200, le=10000)
    incerteza_transito_pct: float = Field(default=12.0, ge=0.0, le=60.0)
    fator_frete_emergencia: float = Field(default=1.85, ge=1.1, le=5.0)
    semente: Optional[int] = Field(default=42)


class PedidoOtimizacao(BaseModel):
    """Payload enviado para calcular a otimização completa e a simulação."""

    nome_cenario: str = Field(default="Malha Personalizada")
    descricao: Optional[str] = Field(default=None)
    nos: list[NoMalha] = Field(..., min_length=2)
    rotas: list[RotaMalha] = Field(..., min_length=1)
    monte_carlo: ConfigMonteCarlo = Field(default_factory=ConfigMonteCarlo)

    @model_validator(mode="after")
    def validar_malha(self) -> "PedidoOtimizacao":
        ids_nos = {no.id for no in self.nos}
        if len(ids_nos) != len(self.nos):
            raise ValueError("Existem pontos com o mesmo ID. Cada ponto precisa de um código único.")

        cds = [n for n in self.nos if n.tipo == "cd" and n.capacidade > 0]
        clientes = [n for n in self.nos if n.tipo == "cliente" and n.demanda > 0]

        if not cds:
            raise ValueError("Cadastre pelo menos um Centro de Distribuição (CD) com capacidade maior que zero.")
        if not clientes:
            raise ValueError("Cadastre pelo menos um Cliente com demanda maior que zero.")

        for idx, rota in enumerate(self.rotas):
            if rota.origem not in ids_nos:
                raise ValueError(f"A rota {idx + 1} usa origem inexistente: '{rota.origem}'.")
            if rota.destino not in ids_nos:
                raise ValueError(f"A rota {idx + 1} usa destino inexistente: '{rota.destino}'.")
            if rota.origem == rota.destino:
                raise ValueError(f"A rota {idx + 1} liga '{rota.origem}' a ele mesmo.")
            if not rota.id:
                rota.id = f"R{idx + 1}_{rota.origem}_{rota.destino}"

        return self


class CaminhoDijkstra(BaseModel):
    origem_id: str
    origem_nome: str
    destino_id: str
    destino_nome: str
    custo_unitario_total: float
    tempo_total_horas: float
    caminho_ids: list[str]
    caminho_nomes: list[str]
    rotas_ids: list[str]
    gargalo_capacidade: float
    dentro_do_prazo: bool
    modo: str = "menor_custo"


class ItemAlocacao(BaseModel):
    origem_id: str
    origem_nome: str
    destino_id: str
    destino_nome: str
    volume: float
    custo_unitario: float
    custo_total: float
    tempo_horas: float
    prazo_max_horas: float
    dentro_do_prazo: bool
    caminho_ids: list[str]
    rotas_ids: list[str] = Field(default_factory=list)
    caminho_texto: str
    emergencia: bool = False


class UsoCapacidadeCD(BaseModel):
    cd_id: str
    cd_nome: str
    capacidade: float
    volume_enviado: float
    uso_pct: float


class ResultadoPlano(BaseModel):
    nome_metodo: str
    custo_total: float
    volume_total_atendido: float
    volume_emergencia: float
    tempo_medio_horas: float
    entregas_no_prazo_pct: float
    alocacoes: list[ItemAlocacao]
    uso_cds: list[UsoCapacidadeCD]
    fluxo_por_aresta: dict[str, float]


class EstatisticaDescritiva(BaseModel):
    media: float
    mediana: float
    desvio_padrao: float
    coeficiente_variacao_pct: float
    minimo: float
    maximo: float
    p5: float
    p25: float
    p75: float
    p90: float
    p95: float
    iqr: float
    risco_atraso_pct: float
    risco_emergencia_pct: float


class RiscoCliente(BaseModel):
    cliente_id: str
    cliente_nome: str
    demanda_base: float
    prazo_max_horas: float
    tempo_antes_horas: float
    tempo_otimizado_horas: float
    risco_atraso_antes_pct: float
    risco_atraso_otimizado_pct: float


class HistogramaMonteCarlo(BaseModel):
    faixas_labels: list[str]
    centros_custo: list[float]
    frequencia_antes: list[int]
    frequencia_otimizado: list[int]


class ResultadoMonteCarlo(BaseModel):
    simulacoes: int
    antes: EstatisticaDescritiva
    otimizado: EstatisticaDescritiva
    histograma: HistogramaMonteCarlo
    risco_por_cliente: list[RiscoCliente]


class ResumoComparativo(BaseModel):
    economia_reais: float
    economia_pct: float
    reducao_risco_atraso_pontos: float
    reducao_tempo_horas: float
    economia_cenario_critico_p95: float
    total_variaveis_pl: int
    total_restricoes_pl: int
    status_solver: str
    tempo_execucao_ms: float
    avisos: list[str]


class RespostaOtimizacao(BaseModel):
    nome_cenario: str
    nos: list[NoMalha]
    rotas: list[RotaMalha]
    caminhos_dijkstra: list[CaminhoDijkstra]
    antes: ResultadoPlano
    otimizado: ResultadoPlano
    monte_carlo: ResultadoMonteCarlo
    comparativo: ResumoComparativo


class PayloadCSVTexto(BaseModel):
    conteudo_csv: str
    nome_arquivo: str = "malha.csv"
