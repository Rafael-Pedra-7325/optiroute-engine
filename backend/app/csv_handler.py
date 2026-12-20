import csv
import io

from .schemas import ConfigMonteCarlo, NoMalha, PedidoOtimizacao, RotaMalha

COLUNAS_CSV = [
    "secao",
    "id",
    "nome",
    "tipo",
    "capacidade",
    "demanda",
    "prazo_max_horas",
    "variacao_demanda_pct",
    "origem",
    "destino",
    "custo_unitario",
    "tempo_horas",
    "capacidade_rota",
    "mao_dupla",
]


def _ler_numero(valor: str | None, padrao: float = 0.0) -> float:
    if valor is None:
        return padrao
    texto = str(valor).strip()
    if not texto:
        return padrao
    # Suporta decimais salvos pelo Excel em português (ex: "13,5" ou "1.250,50")
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    return float(texto)


def _ler_booleano(valor: str | None) -> bool:
    if not valor:
        return False
    return str(valor).strip().lower() in {"sim", "true", "1", "s", "yes", "dupla"}


def exportar_cenario_csv(pedido: PedidoOtimizacao) -> str:
    """Converte uma malha logística para texto CSV fácil de abrir e editar em planilhas."""
    saida = io.StringIO()
    escritor = csv.writer(saida, lineterminator="\n")
    escritor.writerow(COLUNAS_CSV)

    for no in pedido.nos:
        escritor.writerow(
            [
                "NO",
                no.id,
                no.nome,
                no.tipo,
                no.capacidade,
                no.demanda,
                no.prazo_max_horas,
                no.variacao_demanda_pct,
                "",
                "",
                "",
                "",
                "",
                "",
            ]
        )

    for idx, rota in enumerate(pedido.rotas):
        escritor.writerow(
            [
                "ROTA",
                rota.id or f"R{idx + 1}",
                "",
                "",
                "",
                "",
                "",
                "",
                rota.origem,
                rota.destino,
                rota.custo_unitario,
                rota.tempo_horas,
                rota.capacidade_rota,
                "sim" if rota.mao_dupla else "nao",
            ]
        )

    return saida.getvalue()


def importar_cenario_csv(
    conteudo_csv: str,
    nome_cenario: str = "Malha Importada via CSV",
) -> PedidoOtimizacao:
    """Lê um arquivo CSV (separado por vírgula ou ponto e vírgula) e monta o PedidoOtimizacao."""
    texto = conteudo_csv.lstrip("\ufeff").strip()
    if not texto:
        raise ValueError("O arquivo CSV enviado está vazio.")

    linhas_brutas = [ln for ln in texto.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(linhas_brutas) < 2:
        raise ValueError("O CSV precisa ter cabeçalho e pelo menos uma linha de dados.")

    cabecalho_linha = linhas_brutas[0]
    delimitador = ";" if cabecalho_linha.count(";") > cabecalho_linha.count(",") else ","

    leitor = csv.DictReader(io.StringIO("\n".join(linhas_brutas)), delimiter=delimitador)
    if not leitor.fieldnames:
        raise ValueError("Não foi possível identificar as colunas do CSV.")

    nos: list[NoMalha] = []
    rotas: list[RotaMalha] = []

    for num_linha, linha_orig in enumerate(leitor, start=2):
        linha = {
            (k or "").strip().lower(): (v or "").strip()
            for k, v in linha_orig.items()
            if k is not None
        }
        secao = linha.get("secao", "").upper()

        # Caso o usuário não tenha preenchido a coluna 'secao', infere pelos campos preenchidos
        if not secao:
            if linha.get("origem") and linha.get("destino"):
                secao = "ROTA"
            elif linha.get("tipo") or linha.get("nome"):
                secao = "NO"

        try:
            if secao in {"NO", "NÓ", "PONTO", "NODE"}:
                codigo = linha.get("id")
                nome = linha.get("nome") or codigo
                tipo_bruto = linha.get("tipo", "cliente").lower()
                if tipo_bruto in {"cd", "centro", "origem", "deposito", "depósito"}:
                    tipo = "cd"
                elif tipo_bruto in {"hub", "transbordo", "intermediario", "intermediário"}:
                    tipo = "hub"
                else:
                    tipo = "cliente"

                if not codigo:
                    raise ValueError("Faltou o campo 'id' do ponto.")

                nos.append(
                    NoMalha(
                        id=codigo,
                        nome=nome or codigo,
                        tipo=tipo,
                        capacidade=_ler_numero(linha.get("capacidade"), 0.0),
                        demanda=_ler_numero(linha.get("demanda"), 0.0),
                        prazo_max_horas=max(1.0, _ler_numero(linha.get("prazo_max_horas"), 24.0)),
                        variacao_demanda_pct=_ler_numero(linha.get("variacao_demanda_pct"), 15.0),
                    )
                )
            elif secao in {"ROTA", "TRECHO", "ARESTA", "ROUTE"}:
                origem = linha.get("origem")
                destino = linha.get("destino")
                if not origem or not destino:
                    raise ValueError("Toda rota precisa de 'origem' e 'destino'.")

                custo = _ler_numero(linha.get("custo_unitario"), 0.0)
                tempo = _ler_numero(linha.get("tempo_horas"), 0.0)
                if custo <= 0 or tempo <= 0:
                    raise ValueError("'custo_unitario' e 'tempo_horas' precisam ser maiores que zero.")

                cap_rota = _ler_numero(linha.get("capacidade_rota"), 5000.0)
                rotas.append(
                    RotaMalha(
                        id=linha.get("id") or f"R{len(rotas) + 1}_{origem}_{destino}",
                        origem=origem,
                        destino=destino,
                        custo_unitario=custo,
                        tempo_horas=tempo,
                        capacidade_rota=cap_rota if cap_rota > 0 else 5000.0,
                        mao_dupla=_ler_booleano(linha.get("mao_dupla")),
                    )
                )
            else:
                raise ValueError(
                    "Coluna 'secao' inválida. Use 'NO' para pontos da rede ou 'ROTA' para ligações."
                )
        except ValueError as erro:
            raise ValueError(f"Erro na linha {num_linha} do CSV: {erro}") from erro

    return PedidoOtimizacao(
        nome_cenario=nome_cenario,
        descricao="Malha carregada a partir de planilha CSV.",
        nos=nos,
        rotas=rotas,
        monte_carlo=ConfigMonteCarlo(),
    )
