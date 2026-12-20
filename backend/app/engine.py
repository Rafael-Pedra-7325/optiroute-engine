import time

from .graph_dijkstra import garantir_coordenadas, mapear_caminhos_malha
from .monte_carlo import simular_monte_carlo
from .optimizer_lp import calcular_heuristica_simples, calcular_programacao_linear
from .schemas import PedidoOtimizacao, RespostaOtimizacao, ResumoComparativo


def processar_otimizacao(pedido: PedidoOtimizacao) -> RespostaOtimizacao:
    """
    Executa o fluxo completo do OptiRoute Engine:
      1. Posicionamento e montagem do grafo ponderado
      2. Caminhos mínimos via Algoritmo de Dijkstra
      3. Cálculo do cenário base (Heurística Simples)
      4. Cálculo do cenário ótimo (Programação Linear HiGHS)
      5. Simulação de Monte Carlo e Estatística Descritiva
    """
    inicio = time.perf_counter()

    nos_posicionados = garantir_coordenadas(pedido.nos)
    caminhos_principais, catalogo_pl = mapear_caminhos_malha(nos_posicionados, pedido.rotas)

    if not catalogo_pl:
        raise ValueError(
            "Não existe nenhuma ligação válida entre os Centros de Distribuição e os Clientes. "
            "Verifique se as rotas conectam as origens aos destinos."
        )

    plano_antes = calcular_heuristica_simples(
        nos_posicionados,
        pedido.rotas,
        fator_emergencia=pedido.monte_carlo.fator_frete_emergencia,
    )

    plano_otim, num_vars, num_rest, status_solver, avisos = calcular_programacao_linear(
        nos_posicionados,
        pedido.rotas,
        catalogo_pl,
        fator_emergencia=pedido.monte_carlo.fator_frete_emergencia,
    )

    resultado_mc = simular_monte_carlo(
        nos_posicionados,
        pedido.rotas,
        plano_antes,
        plano_otim,
        pedido.monte_carlo,
    )

    economia_reais = round(plano_antes.custo_total - plano_otim.custo_total, 2)
    economia_pct = (
        round((economia_reais / plano_antes.custo_total) * 100.0, 2)
        if plano_antes.custo_total > 0
        else 0.0
    )

    reducao_risco = round(
        resultado_mc.antes.risco_atraso_pct - resultado_mc.otimizado.risco_atraso_pct,
        1,
    )
    reducao_tempo = round(
        plano_antes.tempo_medio_horas - plano_otim.tempo_medio_horas,
        2,
    )
    economia_p95 = round(
        resultado_mc.antes.p95 - resultado_mc.otimizado.p95,
        2,
    )

    duracao_ms = round((time.perf_counter() - inicio) * 1000.0, 2)

    comparativo = ResumoComparativo(
        economia_reais=economia_reais,
        economia_pct=economia_pct,
        reducao_risco_atraso_pontos=reducao_risco,
        reducao_tempo_horas=reducao_tempo,
        economia_cenario_critico_p95=economia_p95,
        total_variaveis_pl=num_vars,
        total_restricoes_pl=num_rest,
        status_solver=status_solver,
        tempo_execucao_ms=duracao_ms,
        avisos=avisos,
    )

    return RespostaOtimizacao(
        nome_cenario=pedido.nome_cenario,
        nos=nos_posicionados,
        rotas=pedido.rotas,
        caminhos_dijkstra=caminhos_principais,
        antes=plano_antes,
        otimizado=plano_otim,
        monte_carlo=resultado_mc,
        comparativo=comparativo,
    )
