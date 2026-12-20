import numpy as np
from scipy.optimize import linprog

from .graph_dijkstra import construir_grafo, dijkstra_menor_caminho
from .schemas import (
    CaminhoDijkstra,
    ItemAlocacao,
    NoMalha,
    ResultadoPlano,
    RotaMalha,
    UsoCapacidadeCD,
)


def _montar_resumo_plano(
    nome_metodo: str,
    alocacoes: list[ItemAlocacao],
    cds: list[NoMalha],
    fluxo_por_aresta: dict[str, float],
) -> ResultadoPlano:
    custo_total = round(sum(a.custo_total for a in alocacoes), 2)
    volume_total = round(sum(a.volume for a in alocacoes), 2)
    volume_emergencia = round(sum(a.volume for a in alocacoes if a.emergencia), 2)

    if volume_total > 0:
        tempo_medio = round(
            sum(a.tempo_horas * a.volume for a in alocacoes) / volume_total, 2
        )
        vol_no_prazo = sum(a.volume for a in alocacoes if a.dentro_do_prazo)
        entregas_no_prazo_pct = round((vol_no_prazo / volume_total) * 100.0, 1)
    else:
        tempo_medio = 0.0
        entregas_no_prazo_pct = 100.0

    enviado_por_cd: dict[str, float] = {cd.id: 0.0 for cd in cds}
    for a in alocacoes:
        if not a.emergencia and a.origem_id in enviado_por_cd:
            enviado_por_cd[a.origem_id] += a.volume

    uso_cds: list[UsoCapacidadeCD] = []
    for cd in cds:
        vol = round(enviado_por_cd.get(cd.id, 0.0), 2)
        pct = round((vol / cd.capacidade) * 100.0, 1) if cd.capacidade > 0 else 0.0
        uso_cds.append(
            UsoCapacidadeCD(
                cd_id=cd.id,
                cd_nome=cd.nome,
                capacidade=round(cd.capacidade, 2),
                volume_enviado=vol,
                uso_pct=pct,
            )
        )

    return ResultadoPlano(
        nome_metodo=nome_metodo,
        custo_total=custo_total,
        volume_total_atendido=volume_total,
        volume_emergencia=volume_emergencia,
        tempo_medio_horas=tempo_medio,
        entregas_no_prazo_pct=entregas_no_prazo_pct,
        alocacoes=alocacoes,
        uso_cds=uso_cds,
        fluxo_por_aresta={k: round(v, 2) for k, v in fluxo_por_aresta.items() if v > 1e-3},
    )


def calcular_heuristica_simples(
    nos: list[NoMalha],
    rotas: list[RotaMalha],
    fator_emergencia: float = 1.85,
) -> ResultadoPlano:
    """
    Cenário 'Antes' (Heurística Tradicional):
    Atende os clientes em ordem de maior pedido, dando preferência a rotas diretas (sem olhar
    atalhos mais baratos por hubs) e consumindo o primeiro CD com saldo na ordem cadastrada.
    """
    cds = [n for n in nos if n.tipo == "cd" and n.capacidade > 0]
    clientes = sorted(
        [n for n in nos if n.tipo == "cliente" and n.demanda > 0],
        key=lambda c: (-c.demanda, c.id),
    )
    mapa_nomes = {n.id: n.nome for n in nos}
    grafo = construir_grafo(rotas)

    saldo_cd = {cd.id: float(cd.capacidade) for cd in cds}
    saldo_rota = {r.id: float(r.capacidade_rota) for r in rotas if r.id}
    fluxo_aresta: dict[str, float] = {r.id: 0.0 for r in rotas if r.id}

    custo_base_medio = (
        float(np.mean([r.custo_unitario for r in rotas])) * 1.8 if rotas else 250.0
    )

    alocacoes: list[ItemAlocacao] = []

    for cli in clientes:
        faltante = float(cli.demanda)

        # Monta opções tradicionais: primeiro rotas diretas na ordem dos CDs, depois caminhos gerais
        opcoes: list[tuple[int, float, NoMalha, list[str], list[str], float]] = []
        for ordem_cd, cd in enumerate(cds):
            # Verifica se existe ligação direta 1 trecho
            diretas = [
                a for a in grafo.get(cd.id, []) if a.destino == cli.id
            ]
            if diretas:
                # Heurística simples costuma escolher a ligação direta padrão
                aresta = diretas[0]
                opcoes.append(
                    (
                        0,  # Prioriza rota direta sem transbordo
                         float(ordem_cd),
                        cd,
                        [cd.id, cli.id],
                        [aresta.rota_id],
                        aresta.custo,
                    )
                )
            else:
                # Se não houver rota direta, procura qualquer caminho possível
                res = dijkstra_menor_caminho(grafo, cd.id, cli.id, criterio="tempo")
                if res:
                    custo_c, _, cam_ids, rot_ids, _ = res
                    opcoes.append((1, float(ordem_cd), cd, cam_ids, rot_ids, custo_c))

        opcoes.sort(key=lambda item: (item[0], item[1]))

        # Calcula tempo de cada opção a partir das rotas usadas
        mapa_tempo_rota = {r.id: r.tempo_horas for r in rotas if r.id}

        for _, _, cd, cam_ids, rot_ids, custo_unit in opcoes:
            if faltante <= 1e-6:
                break
            disp_cd = saldo_cd[cd.id]
            if disp_cd <= 1e-6:
                continue
            disp_rotas = min((saldo_rota.get(rid, 0.0) for rid in rot_ids), default=0.0)
            envio = min(faltante, disp_cd, disp_rotas)
            if envio <= 1e-6:
                continue

            saldo_cd[cd.id] -= envio
            for rid in rot_ids:
                saldo_rota[rid] -= envio
                fluxo_aresta[rid] = fluxo_aresta.get(rid, 0.0) + envio
            faltante -= envio

            tempo_viagem = round(sum(mapa_tempo_rota.get(rid, 0.0) for rid in rot_ids), 2)
            caminho_txt = " → ".join(mapa_nomes.get(nid, nid) for nid in cam_ids)

            alocacoes.append(
                ItemAlocacao(
                    origem_id=cd.id,
                    origem_nome=cd.nome,
                    destino_id=cli.id,
                    destino_nome=cli.nome,
                    volume=round(envio, 2),
                    custo_unitario=round(custo_unit, 2),
                    custo_total=round(envio * custo_unit, 2),
                    tempo_horas=tempo_viagem,
                    prazo_max_horas=cli.prazo_max_horas,
                    dentro_do_prazo=tempo_viagem <= cli.prazo_max_horas + 1e-6,
                    caminho_ids=cam_ids,
                    rotas_ids=rot_ids,
                    caminho_texto=caminho_txt,
                    emergencia=False,
                )
            )

        if faltante > 1e-4:
            custo_emerg = round(custo_base_medio * fator_emergencia, 2)
            tempo_emerg = round(cli.prazo_max_horas * 1.15, 2)
            alocacoes.append(
                ItemAlocacao(
                    origem_id="SPOT",
                    origem_nome="Frete Spot / Emergência",
                    destino_id=cli.id,
                    destino_nome=cli.nome,
                    volume=round(faltante, 2),
                    custo_unitario=custo_emerg,
                    custo_total=round(faltante * custo_emerg, 2),
                    tempo_horas=tempo_emerg,
                    prazo_max_horas=cli.prazo_max_horas,
                    dentro_do_prazo=False,
                    caminho_ids=["SPOT", cli.id],
                    caminho_texto=f"Contratação Emergencial → {cli.nome}",
                    emergencia=True,
                )
            )

    return _montar_resumo_plano(
        "Heurística Simples (Antes)", alocacoes, cds, fluxo_aresta
    )


def calcular_programacao_linear(
    nos: list[NoMalha],
    rotas: list[RotaMalha],
    catalogo_caminhos: list[CaminhoDijkstra],
    fator_emergencia: float = 1.85,
) -> tuple[ResultadoPlano, int, int, str, list[str]]:
    """
    Cenário 'Otimizado' usando Programação Linear (Solver HiGHS do SciPy):
    Minimiza o custo total de transporte sujeito a:
      1. Atendimento integral da demanda de cada cliente
      2. Limite de capacidade de cada Centro de Distribuição (CD)
      3. Limite de capacidade de cada trecho/rota do grafo
      4. Restrição de tempo máximo de entrega (SLA) por cliente
    """
    cds = [n for n in nos if n.tipo == "cd" and n.capacidade > 0]
    clientes = [n for n in nos if n.tipo == "cliente" and n.demanda > 0]
    rotas_validas = [r for r in rotas if r.id]

    num_caminhos = len(catalogo_caminhos)
    num_clientes = len(clientes)

    # Variáveis de decisão:
    # [0 .. K-1]             -> x_p: volume enviado pelo caminho p
    # [K .. K+C-1]           -> s_cap_j: volume em frete emergencial caso falte capacidade física
    # [K+C .. K+2C-1]        -> s_tempo_j: folga penalizada caso o prazo SLA seja fisicamente impossível
    total_vars = num_caminhos + 2 * num_clientes

    maior_custo_caminho = max(
        (c.custo_unitario_total for c in catalogo_caminhos),
        default=float(np.mean([r.custo_unitario for r in rotas])) * 2.0,
    )
    custo_spot_real = round(maior_custo_caminho * fator_emergencia, 2)
    penalidade_spot_pl = maior_custo_caminho * fator_emergencia * 6.0
    penalidade_atraso_pl = maior_custo_caminho * 3.5

    c_obj = np.zeros(total_vars, dtype=float)
    for p_idx, cam in enumerate(catalogo_caminhos):
        # Pequeno desempate pelo menor tempo quando dois caminhos têm exatamente o mesmo custo
        c_obj[p_idx] = cam.custo_unitario_total + (cam.tempo_total_horas * 1e-4)

    for j_idx in range(num_clientes):
        c_obj[num_caminhos + j_idx] = penalidade_spot_pl
        c_obj[num_caminhos + num_clientes + j_idx] = penalidade_atraso_pl

    # 1. Restrições de Igualdade (Demanda de cada cliente): sum(x_p) + s_cap_j = Demanda_j
    A_eq = np.zeros((num_clientes, total_vars), dtype=float)
    b_eq = np.zeros(num_clientes, dtype=float)

    for j_idx, cli in enumerate(clientes):
        b_eq[j_idx] = cli.demanda
        A_eq[j_idx, num_caminhos + j_idx] = 1.0
        for p_idx, cam in enumerate(catalogo_caminhos):
            if cam.destino_id == cli.id:
                A_eq[j_idx, p_idx] = 1.0

    # 2. Restrições de Desigualdade (Capacidade dos CDs, Capacidade das Rotas e Prazo Máximo)
    linhas_ub: list[np.ndarray] = []
    valores_ub: list[float] = []

    # 2a. Capacidade de cada CD: sum_{p saindo do CD i} x_p <= Capacidade_i
    for cd in cds:
        linha = np.zeros(total_vars, dtype=float)
        tem_caminho = False
        for p_idx, cam in enumerate(catalogo_caminhos):
            if cam.origem_id == cd.id:
                linha[p_idx] = 1.0
                tem_caminho = True
        if tem_caminho:
            linhas_ub.append(linha)
            valores_ub.append(cd.capacidade)

    # 2b. Capacidade de cada rota/aresta do grafo: sum_{p que usa a rota r} x_p <= CapacidadeRota_r
    for rota in rotas_validas:
        linha = np.zeros(total_vars, dtype=float)
        usada = False
        for p_idx, cam in enumerate(catalogo_caminhos):
            if rota.id in cam.rotas_ids:
                linha[p_idx] = 1.0
                usada = True
        if usada:
            linhas_ub.append(linha)
            valores_ub.append(rota.capacidade_rota)

    # 2c. Restrição de Tempo (SLA): sum_{p -> j} max(0, tempo_p - prazo_j) * x_p - s_tempo_j <= 0
    for j_idx, cli in enumerate(clientes):
        linha = np.zeros(total_vars, dtype=float)
        tem_excesso = False
        for p_idx, cam in enumerate(catalogo_caminhos):
            if cam.destino_id == cli.id:
                excesso_horas = max(0.0, cam.tempo_total_horas - cli.prazo_max_horas)
                if excesso_horas > 1e-6:
                    linha[p_idx] = excesso_horas
                    tem_excesso = True
        if tem_excesso:
            linha[num_caminhos + num_clientes + j_idx] = -1.0
            linhas_ub.append(linha)
            valores_ub.append(0.0)

    A_ub = np.vstack(linhas_ub) if linhas_ub else None
    b_ub = np.array(valores_ub, dtype=float) if valores_ub else None
    bounds = [(0.0, None)] * total_vars

    resultado = linprog(
        c_obj,
        A_ub=A_ub,
        b_ub=b_ub,
        A_eq=A_eq,
        b_eq=b_eq,
        bounds=bounds,
        method="highs",
    )

    avisos: list[str] = []
    alocacoes: list[ItemAlocacao] = []
    fluxo_aresta: dict[str, float] = {r.id: 0.0 for r in rotas_validas if r.id}

    if not resultado.success:
        avisos.append(
            "O solver encontrou uma restrição incompatível na rede; exibindo solução de contingência."
        )
        plano_fallback = calcular_heuristica_simples(nos, rotas, fator_emergencia)
        return (
            plano_fallback,
            total_vars,
            num_clientes + len(linhas_ub),
            "Contingência",
            avisos,
        )

    x_sol = resultado.x
    mapa_clientes = {c.id: c for c in clientes}

    for p_idx, cam in enumerate(catalogo_caminhos):
        vol = float(x_sol[p_idx])
        if vol <= 1e-4:
            continue
        cli = mapa_clientes[cam.destino_id]
        for rid in cam.rotas_ids:
            fluxo_aresta[rid] = fluxo_aresta.get(rid, 0.0) + vol

        alocacoes.append(
            ItemAlocacao(
                origem_id=cam.origem_id,
                origem_nome=cam.origem_nome,
                destino_id=cam.destino_id,
                destino_nome=cam.destino_nome,
                volume=round(vol, 2),
                custo_unitario=round(cam.custo_unitario_total, 2),
                custo_total=round(vol * cam.custo_unitario_total, 2),
                tempo_horas=round(cam.tempo_total_horas, 2),
                prazo_max_horas=cli.prazo_max_horas,
                dentro_do_prazo=cam.tempo_total_horas <= cli.prazo_max_horas + 1e-6,
                caminho_ids=cam.caminho_ids,
                rotas_ids=cam.rotas_ids,
                caminho_texto=" → ".join(cam.caminho_nomes),
                emergencia=False,
            )
        )

    for j_idx, cli in enumerate(clientes):
        vol_spot = float(x_sol[num_caminhos + j_idx])
        folga_tempo = float(x_sol[num_caminhos + num_clientes + j_idx])

        if vol_spot > 1e-3:
            avisos.append(
                f"Capacidade insuficiente na malha para atender todo o pedido de '{cli.nome}': "
                f"{vol_spot:.1f} un. alocadas via frete emergencial."
            )
            alocacoes.append(
                ItemAlocacao(
                    origem_id="SPOT",
                    origem_nome="Frete Spot / Emergência",
                    destino_id=cli.id,
                    destino_nome=cli.nome,
                    volume=round(vol_spot, 2),
                    custo_unitario=custo_spot_real,
                    custo_total=round(vol_spot * custo_spot_real, 2),
                    tempo_horas=round(cli.prazo_max_horas * 1.15, 2),
                    prazo_max_horas=cli.prazo_max_horas,
                    dentro_do_prazo=False,
                    caminho_ids=["SPOT", cli.id],
                    caminho_texto=f"Contratação Emergencial → {cli.nome}",
                    emergencia=True,
                )
            )
        elif folga_tempo > 1e-3:
            avisos.append(
                f"Não há capacidade suficiente em rotas dentro de {cli.prazo_max_horas:.0f}h para '{cli.nome}'; "
                "o modelo escolheu a alternativa mais rápida disponível."
            )

    alocacoes.sort(key=lambda a: (a.destino_nome, -a.volume))
    total_restricoes = num_clientes + len(linhas_ub)

    plano = _montar_resumo_plano(
        "Programação Linear + Dijkstra (Otimizado)", alocacoes, cds, fluxo_aresta
    )
    return plano, total_vars, total_restricoes, "Ótimo Global (HiGHS)", avisos
