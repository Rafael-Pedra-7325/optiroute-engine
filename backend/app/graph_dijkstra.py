import heapq
from dataclasses import dataclass
from typing import Literal

from .schemas import CaminhoDijkstra, NoMalha, RotaMalha


@dataclass(frozen=True)
class ArestaGrafo:
    rota_id: str
    origem: str
    destino: str
    custo: float
    tempo: float
    capacidade: float


def garantir_coordenadas(nos: list[NoMalha]) -> list[NoMalha]:
    """Preenche posições (x, y) automáticas caso o usuário cadastre via formulário ou CSV sem coordenadas."""
    grupos: dict[str, list[NoMalha]] = {"cd": [], "hub": [], "cliente": []}
    for no in nos:
        grupos[no.tipo].append(no)

    colunas_x = {"cd": 14.0, "hub": 50.0, "cliente": 86.0}
    atualizados: dict[str, NoMalha] = {}

    for tipo, lista in grupos.items():
        total = len(lista)
        for idx, no in enumerate(lista):
            x = no.x
            y = no.y
            if x is None:
                x = colunas_x[tipo]
            if y is None:
                if total == 1:
                    y = 50.0
                else:
                    margem = 16.0
                    passo = (100.0 - 2 * margem) / (total - 1)
                    y = round(margem + idx * passo, 1)
            atualizados[no.id] = no.model_copy(update={"x": x, "y": y})

    return [atualizados[no.id] for no in nos]


def construir_grafo(rotas: list[RotaMalha]) -> dict[str, list[ArestaGrafo]]:
    """Monta a lista de adjacência do grafo ponderado a partir das rotas cadastradas."""
    grafo: dict[str, list[ArestaGrafo]] = {}

    for idx, rota in enumerate(rotas):
        rota_id = rota.id or f"R{idx + 1}_{rota.origem}_{rota.destino}"
        aresta_ida = ArestaGrafo(
            rota_id=rota_id,
            origem=rota.origem,
            destino=rota.destino,
            custo=rota.custo_unitario,
            tempo=rota.tempo_horas,
            capacidade=rota.capacidade_rota,
        )
        grafo.setdefault(rota.origem, []).append(aresta_ida)

        if rota.mao_dupla:
            aresta_volta = ArestaGrafo(
                rota_id=rota_id,
                origem=rota.destino,
                destino=rota.origem,
                custo=rota.custo_unitario,
                tempo=rota.tempo_horas,
                capacidade=rota.capacidade_rota,
            )
            grafo.setdefault(rota.destino, []).append(aresta_volta)

    return grafo


def dijkstra_menor_caminho(
    grafo: dict[str, list[ArestaGrafo]],
    origem: str,
    destino: str,
    criterio: Literal["custo", "tempo"] = "custo",
    arestas_bloqueadas: set[str] | None = None,
) -> tuple[float, float, list[str], list[str], float] | None:
    """
    Algoritmo de Dijkstra com fila de prioridade (heapq).
    Retorna (custo_total, tempo_total, caminho_nos, rotas_usadas, gargalo_capacidade)
    ou None se não existir caminho entre origem e destino.
    """
    bloqueadas = arestas_bloqueadas or set()
    # Fila: (peso_prioridade, peso_secundario, no_atual, custo_acum, tempo_acum, caminho_nos, rotas_ids, gargalo)
    fila: list[tuple[float, float, str, float, float, list[str], list[str], float]] = [
        (0.0, 0.0, origem, 0.0, 0.0, [origem], [], float("inf"))
    ]
    melhor_peso: dict[str, float] = {}

    while fila:
        peso_p, _, atual, custo_ac, tempo_ac, caminho, rotas_usadas, gargalo = heapq.heappop(fila)

        if atual == destino and len(caminho) > 1:
            return (
                round(custo_ac, 4),
                round(tempo_ac, 4),
                caminho,
                rotas_usadas,
                gargalo if gargalo != float("inf") else 0.0,
            )

        if atual in melhor_peso and peso_p > melhor_peso[atual] + 1e-9:
            continue
        melhor_peso[atual] = peso_p

        for aresta in grafo.get(atual, []):
            if aresta.rota_id in bloqueadas:
                continue
            if aresta.destino in caminho:
                continue  # Evita ciclos

            novo_custo = custo_ac + aresta.custo
            novo_tempo = tempo_ac + aresta.tempo
            novo_gargalo = min(gargalo, aresta.capacidade)

            prioridade = novo_custo if criterio == "custo" else novo_tempo
            secundario = novo_tempo if criterio == "custo" else novo_custo

            if aresta.destino not in melhor_peso or prioridade < melhor_peso[aresta.destino] - 1e-9:
                heapq.heappush(
                    fila,
                    (
                        prioridade,
                        secundario,
                        aresta.destino,
                        novo_custo,
                        novo_tempo,
                        caminho + [aresta.destino],
                        rotas_usadas + [aresta.rota_id],
                        novo_gargalo,
                    ),
                )

    return None


def dijkstra_custo_com_prazo(
    grafo: dict[str, list[ArestaGrafo]],
    origem: str,
    destino: str,
    prazo_max_horas: float,
) -> tuple[float, float, list[str], list[str], float] | None:
    """
    Busca de caminho mínimo restrita por tempo (Dijkstra com rótulos de Pareto custo x tempo).
    Encontra a rota mais barata que não ultrapassa o prazo máximo do cliente.
    """
    fila: list[tuple[float, float, str, list[str], list[str], float]] = [
        (0.0, 0.0, origem, [origem], [], float("inf"))
    ]
    # Guarda o menor tempo já visto para chegar em cada nó com custo menor ou igual
    menor_tempo_visto: dict[str, float] = {}

    while fila:
        custo_ac, tempo_ac, atual, caminho, rotas_usadas, gargalo = heapq.heappop(fila)

        if tempo_ac > prazo_max_horas + 1e-9:
            continue

        if atual == destino and len(caminho) > 1:
            return (
                round(custo_ac, 4),
                round(tempo_ac, 4),
                caminho,
                rotas_usadas,
                gargalo if gargalo != float("inf") else 0.0,
            )

        # Se já chegamos nesse nó antes pagando menos (fila ordenada por custo) E gastando menos tempo, poda
        if atual in menor_tempo_visto and tempo_ac >= menor_tempo_visto[atual] - 1e-9:
            continue
        menor_tempo_visto[atual] = tempo_ac

        for aresta in grafo.get(atual, []):
            if aresta.destino in caminho:
                continue
            novo_tempo = tempo_ac + aresta.tempo
            if novo_tempo > prazo_max_horas + 1e-9:
                continue
            novo_custo = custo_ac + aresta.custo
            novo_gargalo = min(gargalo, aresta.capacidade)
            heapq.heappush(
                fila,
                (
                    novo_custo,
                    novo_tempo,
                    aresta.destino,
                    caminho + [aresta.destino],
                    rotas_usadas + [aresta.rota_id],
                    novo_gargalo,
                ),
            )

    return None


def mapear_caminhos_malha(
    nos: list[NoMalha], rotas: list[RotaMalha]
) -> tuple[list[CaminhoDijkstra], list[CaminhoDijkstra]]:
    """
    Calcula os caminhos entre todos os CDs e Clientes usando Dijkstra.
    Retorna:
      1. caminhos_principais: o caminho ótimo (menor custo) de cada par CD -> Cliente para exibição
      2. catalogo_pl: lista expandida com alternativas rápidas/secundárias para a Programação Linear
    """
    grafo = construir_grafo(rotas)
    mapa_nomes = {n.id: n.nome for n in nos}
    mapa_rotas = {r.id: r.capacidade_rota for r in rotas if r.id}

    cds = [n for n in nos if n.tipo == "cd" and n.capacidade > 0]
    clientes = [n for n in nos if n.tipo == "cliente" and n.demanda > 0]

    caminhos_principais: list[CaminhoDijkstra] = []
    catalogo_pl: list[CaminhoDijkstra] = []
    chaves_vistas: set[tuple[str, ...]] = set()

    def registrar_catalogo(
        cd: NoMalha,
        cli: NoMalha,
        dados: tuple[float, float, list[str], list[str], float],
        modo: str,
    ) -> CaminhoDijkstra:
        custo, tempo, caminho_ids, rotas_ids, gargalo = dados
        item = CaminhoDijkstra(
            origem_id=cd.id,
            origem_nome=cd.nome,
            destino_id=cli.id,
            destino_nome=cli.nome,
            custo_unitario_total=round(custo, 2),
            tempo_total_horas=round(tempo, 2),
            caminho_ids=caminho_ids,
            caminho_nomes=[mapa_nomes.get(nid, nid) for nid in caminho_ids],
            rotas_ids=rotas_ids,
            gargalo_capacidade=round(gargalo, 2),
            dentro_do_prazo=tempo <= cli.prazo_max_horas + 1e-6,
            modo=modo,
        )
        assinatura = tuple(caminho_ids) + tuple(rotas_ids)
        if assinatura not in chaves_vistas:
            chaves_vistas.add(assinatura)
            catalogo_pl.append(item)
        return item

    for cd in cds:
        for cli in clientes:
            res_custo = dijkstra_menor_caminho(grafo, cd.id, cli.id, criterio="custo")
            if not res_custo:
                continue

            item_principal = registrar_catalogo(cd, cli, res_custo, "menor_custo")
            caminhos_principais.append(item_principal)

            # Se o caminho mais barato passa do prazo do cliente, procura alternativa dentro do prazo
            if not item_principal.dentro_do_prazo:
                res_prazo = dijkstra_custo_com_prazo(grafo, cd.id, cli.id, cli.prazo_max_horas)
                if res_prazo:
                    registrar_catalogo(cd, cli, res_prazo, "dentro_do_prazo")

            # Adiciona também o caminho mais rápido caso seja diferente
            res_rapido = dijkstra_menor_caminho(grafo, cd.id, cli.id, criterio="tempo")
            if res_rapido:
                registrar_catalogo(cd, cli, res_rapido, "mais_rapido")

            # Se o caminho principal tem um trecho gargalo, busca uma rota alternativa desviando dele
            rotas_principais = res_custo[3]
            if rotas_principais:
                gargalo_id = min(rotas_principais, key=lambda rid: mapa_rotas.get(rid, float("inf")))
                res_alt = dijkstra_menor_caminho(
                    grafo,
                    cd.id,
                    cli.id,
                    criterio="custo",
                    arestas_bloqueadas={gargalo_id},
                )
                if res_alt:
                    registrar_catalogo(cd, cli, res_alt, "alternativa_capacidade")

    return caminhos_principais, catalogo_pl
