import numpy as np

from .schemas import (
    ConfigMonteCarlo,
    EstatisticaDescritiva,
    HistogramaMonteCarlo,
    NoMalha,
    ResultadoMonteCarlo,
    ResultadoPlano,
    RiscoCliente,
    RotaMalha,
)


def _formatar_moeda_curta(valor: float) -> str:
    if valor >= 1_000_000:
        return f"R$ {valor / 1_000_000:.2f}M".replace(".", ",")
    if valor >= 1_000:
        return f"R$ {valor / 1_000:.1f}k".replace(".", ",")
    return f"R$ {valor:.0f}"


def _calcular_estatisticas(
    custos: np.ndarray,
    taxa_atraso_cenario: np.ndarray,
    teve_emergencia: np.ndarray,
) -> EstatisticaDescritiva:
    media = float(np.mean(custos))
    desvio = float(np.std(custos, ddof=1)) if len(custos) > 1 else 0.0
    cv = (desvio / media * 100.0) if media > 0 else 0.0

    p5, p25, p50, p75, p90, p95 = [
        float(v) for v in np.percentile(custos, [5, 25, 50, 75, 90, 95])
    ]

    return EstatisticaDescritiva(
        media=round(media, 2),
        mediana=round(p50, 2),
        desvio_padrao=round(desvio, 2),
        coeficiente_variacao_pct=round(cv, 2),
        minimo=round(float(np.min(custos)), 2),
        maximo=round(float(np.max(custos)), 2),
        p5=round(p5, 2),
        p25=round(p25, 2),
        p75=round(p75, 2),
        p90=round(p90, 2),
        p95=round(p95, 2),
        iqr=round(p75 - p25, 2),
        risco_atraso_pct=round(float(np.mean(taxa_atraso_cenario)) * 100.0, 1),
        risco_emergencia_pct=round(float(np.mean(teve_emergencia)) * 100.0, 1),
    )


def _avaliar_plano_sob_incerteza(
    plano: ResultadoPlano,
    cds: list[NoMalha],
    clientes: list[NoMalha],
    rotas: list[RotaMalha],
    fator_demanda: np.ndarray,
    fator_transito: np.ndarray,
    fator_emergencia: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """
    Avalia N rodadas estocásticas de forma vetorizada para um plano logístico.
    Retorna:
      - custos_totais (N,)
      - proporcao_pedidos_atrasados_por_rodada (N,)
      - precisou_emergencia_por_rodada (N,)
      - atraso_por_cliente: dict[cliente_id -> array booleano (N,)]
    """
    n_sim = fator_demanda.shape[0]
    idx_cli = {c.id: i for i, c in enumerate(clientes)}
    idx_cd = {cd.id: i for i, cd in enumerate(cds)}
    idx_rota = {r.id: i for i, r in enumerate(rotas) if r.id}

    cap_cds = np.array([cd.capacidade for cd in cds], dtype=float)
    cap_rotas = np.array([r.capacidade_rota for r in rotas if r.id], dtype=float)
    tempo_base_rotas = np.array([r.tempo_horas for r in rotas if r.id], dtype=float)

    custos_totais = np.zeros(n_sim, dtype=float)
    uso_cds_sim = np.zeros((n_sim, len(cds)), dtype=float)
    uso_rotas_sim = np.zeros((n_sim, len(idx_rota)), dtype=float)
    precisou_emergencia = np.zeros(n_sim, dtype=bool)

    custo_medio_unit = (
        float(np.mean([a.custo_unitario for a in plano.alocacoes]))
        if plano.alocacoes
        else 150.0
    )

    # Passo 1: Escala volumes de cada alocação conforme o choque de demanda do cliente naquela rodada
    volumes_aloc: list[np.ndarray] = []
    for aloc in plano.alocacoes:
        c_i = idx_cli.get(aloc.destino_id, 0)
        vol_sim = aloc.volume * fator_demanda[:, c_i]
        volumes_aloc.append(vol_sim)
        custos_totais += vol_sim * aloc.custo_unitario

        if aloc.emergencia:
            precisou_emergencia |= vol_sim > 1e-3
        elif aloc.origem_id in idx_cd:
            uso_cds_sim[:, idx_cd[aloc.origem_id]] += vol_sim

        for rid in aloc.rotas_ids:
            if rid in idx_rota:
                uso_rotas_sim[:, idx_rota[rid]] += vol_sim

    # Passo 2: Penalidade financeira e gargalo operacional quando pico de demanda estoura CDs ou rotas
    if len(cds) > 0:
        excesso_cd = np.maximum(0.0, uso_cds_sim - cap_cds[None, :])
        total_excesso_cd = np.sum(excesso_cd, axis=1)
        precisou_emergencia |= total_excesso_cd > 1e-3
        # Custo extra por acionar frete/estoque emergencial no excedente
        custos_totais += total_excesso_cd * custo_medio_unit * (fator_emergencia - 1.0)
        taxa_ocupacao_cd = np.divide(
            uso_cds_sim,
            np.maximum(cap_cds[None, :], 1e-6),
        )
    else:
        taxa_ocupacao_cd = np.zeros((n_sim, 0), dtype=float)

    if len(idx_rota) > 0:
        excesso_rota = np.maximum(0.0, uso_rotas_sim - cap_rotas[None, :])
        total_excesso_rota = np.sum(excesso_rota, axis=1)
        precisou_emergencia |= total_excesso_rota > 1e-3
        custos_totais += total_excesso_rota * custo_medio_unit * 0.45
        taxa_ocupacao_rota = np.divide(
            uso_rotas_sim,
            np.maximum(cap_rotas[None, :], 1e-6),
        )
    else:
        taxa_ocupacao_rota = np.zeros((n_sim, 0), dtype=float)

    # Passo 3: Calcula o tempo real de entrega por cliente em cada rodada e verifica estouro do prazo (SLA)
    atraso_por_cliente: dict[str, np.ndarray] = {
        c.id: np.zeros(n_sim, dtype=bool) for c in clientes
    }

    for aloc in plano.alocacoes:
        if aloc.volume <= 1e-4:
            continue

        if aloc.emergencia or not aloc.rotas_ids:
            # Frete emergencial sofre alta volatilidade de disponibilidade
            tempo_sim = np.full(n_sim, aloc.tempo_horas, dtype=float)
        else:
            tempo_sim = np.zeros(n_sim, dtype=float)
            for rid in aloc.rotas_ids:
                if rid in idx_rota:
                    r_i = idx_rota[rid]
                    tempo_trecho = tempo_base_rotas[r_i] * fator_transito[:, r_i]
                    # Se a rota opera acima de 95% do limite, há fila/congestionamento logístico
                    fila_rota = np.maximum(0.0, taxa_ocupacao_rota[:, r_i] - 0.95) * 8.0
                    tempo_sim += tempo_trecho + fila_rota

            # Se o CD de origem opera acima de 95% da capacidade, adiciona fila de expedição
            if aloc.origem_id in idx_cd:
                cd_i = idx_cd[aloc.origem_id]
                fila_expedicao = np.maximum(0.0, taxa_ocupacao_cd[:, cd_i] - 0.95) * 10.0
                tempo_sim += fila_expedicao

        estourou_sla = tempo_sim > (aloc.prazo_max_horas + 1e-6)
        atraso_por_cliente[aloc.destino_id] |= estourou_sla

    if clientes:
        matriz_atrasos = np.column_stack([atraso_por_cliente[c.id] for c in clientes])
        # Fração dos clientes/entregas com atraso ou ocorrência de atraso na malha
        # Usamos a proporção de pedidos com violação de SLA ponderada na operação
        pesos_demanda = np.array([c.demanda for c in clientes], dtype=float)
        pesos_norm = pesos_demanda / max(float(np.sum(pesos_demanda)), 1e-6)
        taxa_atraso_cenario = matriz_atrasos.astype(float) @ pesos_norm
    else:
        taxa_atraso_cenario = np.zeros(n_sim, dtype=float)

    return custos_totais, taxa_atraso_cenario, precisou_emergencia, atraso_por_cliente


def simular_monte_carlo(
    nos: list[NoMalha],
    rotas: list[RotaMalha],
    plano_antes: ResultadoPlano,
    plano_otimizado: ResultadoPlano,
    config: ConfigMonteCarlo,
) -> ResultadoMonteCarlo:
    """
    Executa a Simulação de Monte Carlo comparando o comportamento da Heurística Simples
    contra a Programação Linear sob oscilações reais de demanda e tempo de trânsito.
    """
    cds = [n for n in nos if n.tipo == "cd" and n.capacidade > 0]
    clientes = [n for n in nos if n.tipo == "cliente" and n.demanda > 0]
    rotas_validas = [r for r in rotas if r.id]

    n_sim = config.simulacoes
    rng = np.random.default_rng(config.semente)

    # Sorteia multiplicadores de demanda por cliente (Normal truncada em [0.35, 2.25])
    desvios_cli = np.array(
        [c.variacao_demanda_pct / 100.0 for c in clientes], dtype=float
    )
    fator_demanda = np.ones((n_sim, len(clientes)), dtype=float)
    for idx, sigma in enumerate(desvios_cli):
        if sigma > 1e-6:
            amostras = rng.normal(loc=1.0, scale=sigma, size=n_sim)
            fator_demanda[:, idx] = np.clip(amostras, 0.35, 2.25)

    # Sorteia variações no tempo de estrada/trânsito (Log-normal assimétrica à direita, média = 1.0)
    sigma_t = config.incerteza_transito_pct / 100.0
    if sigma_t > 1e-6 and len(rotas_validas) > 0:
        var_ln = np.log(1.0 + sigma_t**2)
        sigma_ln = np.sqrt(var_ln)
        mu_ln = -0.5 * var_ln
        fator_transito = rng.lognormal(
            mean=mu_ln, sigma=sigma_ln, size=(n_sim, len(rotas_validas))
        )
    else:
        fator_transito = np.ones((n_sim, max(len(rotas_validas), 1)), dtype=float)

    custos_antes, atraso_antes, emerg_antes, cli_atraso_antes = (
        _avaliar_plano_sob_incerteza(
            plano_antes,
            cds,
            clientes,
            rotas_validas,
            fator_demanda,
            fator_transito,
            config.fator_frete_emergencia,
        )
    )

    custos_otim, atraso_otim, emerg_otim, cli_atraso_otim = (
        _avaliar_plano_sob_incerteza(
            plano_otimizado,
            cds,
            clientes,
            rotas_validas,
            fator_demanda,
            fator_transito,
            config.fator_frete_emergencia,
        )
    )

    est_antes = _calcular_estatisticas(custos_antes, atraso_antes, emerg_antes)
    est_otim = _calcular_estatisticas(custos_otim, atraso_otim, emerg_otim)

    # Constrói histograma compartilhado para comparação justa no Chart.js
    limite_inf = min(float(np.percentile(custos_antes, 0.5)), float(np.percentile(custos_otim, 0.5)))
    limite_sup = max(float(np.percentile(custos_antes, 99.5)), float(np.percentile(custos_otim, 99.5)))
    if limite_sup <= limite_inf + 1.0:
        limite_sup = limite_inf + 1000.0

    num_faixas = 18
    bordas = np.linspace(limite_inf * 0.98, limite_sup * 1.02, num_faixas + 1)
    freq_antes, _ = np.histogram(custos_antes, bins=bordas)
    freq_otim, _ = np.histogram(custos_otim, bins=bordas)
    centros = (bordas[:-1] + bordas[1:]) / 2.0
    labels = [_formatar_moeda_curta(float(v)) for v in centros]

    histograma = HistogramaMonteCarlo(
        faixas_labels=labels,
        centros_custo=[round(float(v), 2) for v in centros],
        frequencia_antes=[int(v) for v in freq_antes],
        frequencia_otimizado=[int(v) for v in freq_otim],
    )

    # Calcula tempo médio base e risco de atraso por cliente
    def _tempo_cliente(plano: ResultadoPlano, cid: str) -> float:
        itens = [a for a in plano.alocacoes if a.destino_id == cid and a.volume > 0]
        if not itens:
            return 0.0
        vol = sum(a.volume for a in itens)
        return round(sum(a.tempo_horas * a.volume for a in itens) / max(vol, 1e-6), 1)

    risco_clientes: list[RiscoCliente] = []
    for cli in clientes:
        risco_a = float(np.mean(cli_atraso_antes[cli.id])) * 100.0
        risco_o = float(np.mean(cli_atraso_otim[cli.id])) * 100.0
        risco_clientes.append(
            RiscoCliente(
                cliente_id=cli.id,
                cliente_nome=cli.nome,
                demanda_base=round(cli.demanda, 2),
                prazo_max_horas=round(cli.prazo_max_horas, 1),
                tempo_antes_horas=_tempo_cliente(plano_antes, cli.id),
                tempo_otimizado_horas=_tempo_cliente(plano_otimizado, cli.id),
                risco_atraso_antes_pct=round(risco_a, 1),
                risco_atraso_otimizado_pct=round(risco_o, 1),
            )
        )

    return ResultadoMonteCarlo(
        simulacoes=n_sim,
        antes=est_antes,
        otimizado=est_otim,
        histograma=histograma,
        risco_por_cliente=risco_clientes,
    )
