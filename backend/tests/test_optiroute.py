import unittest
from fastapi.testclient import TestClient

from backend.app.csv_handler import exportar_cenario_csv, importar_cenario_csv
from backend.app.engine import processar_otimizacao
from backend.app.graph_dijkstra import construir_grafo, dijkstra_custo_com_prazo, dijkstra_menor_caminho
from backend.app.main import app
from backend.app.scenarios import listar_cenarios_prontos
from backend.app.schemas import ConfigMonteCarlo, NoMalha, PedidoOtimizacao, RotaMalha


class TestOptiRouteEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_dijkstra_encontra_atalho_mais_barato_por_hub(self) -> None:
        rotas = [
            RotaMalha(id="R_DIRETA", origem="CD1", destino="CLI1", custo_unitario=250, tempo_horas=10),
            RotaMalha(id="R_HUB_A", origem="CD1", destino="HUB1", custo_unitario=70, tempo_horas=6),
            RotaMalha(id="R_HUB_B", origem="HUB1", destino="CLI1", custo_unitario=90, tempo_horas=7),
        ]
        grafo = construir_grafo(rotas)
        res = dijkstra_menor_caminho(grafo, "CD1", "CLI1", criterio="custo")
        self.assertIsNotNone(res)
        assert res is not None
        custo, tempo, caminho, rotas_usadas, _ = res
        self.assertAlmostEqual(custo, 160.0)
        self.assertAlmostEqual(tempo, 13.0)
        self.assertEqual(caminho, ["CD1", "HUB1", "CLI1"])
        self.assertEqual(rotas_usadas, ["R_HUB_A", "R_HUB_B"])

        # Se o prazo máximo for 11h, a busca restrita por tempo deve escolher a rota direta de 10h
        res_prazo = dijkstra_custo_com_prazo(grafo, "CD1", "CLI1", prazo_max_horas=11.0)
        self.assertIsNotNone(res_prazo)
        assert res_prazo is not None
        self.assertAlmostEqual(res_prazo[0], 250.0)
        self.assertEqual(res_prazo[2], ["CD1", "CLI1"])

    def test_programacao_linear_respeita_capacidade_demanda_e_prazo(self) -> None:
        pedido = PedidoOtimizacao(
            nome_cenario="Teste Restrições PL",
            monte_carlo=ConfigMonteCarlo(simulacoes=500, semente=10),
            nos=[
                NoMalha(id="CD_BARATO", nome="CD Barato", tipo="cd", capacidade=100),
                NoMalha(id="CD_RAPIDO", nome="CD Rápido", tipo="cd", capacidade=200),
                NoMalha(id="CLI_NORMAL", nome="Cliente Normal", tipo="cliente", demanda=120, prazo_max_horas=24),
                NoMalha(id="CLI_URGENTE", nome="Cliente Urgente", tipo="cliente", demanda=80, prazo_max_horas=8),
            ],
            rotas=[
                # CD_BARATO custa pouco, mas leva 15h (estoura o prazo de 8h do CLI_URGENTE)
                RotaMalha(id="R1", origem="CD_BARATO", destino="CLI_NORMAL", custo_unitario=50, tempo_horas=14),
                RotaMalha(id="R2", origem="CD_BARATO", destino="CLI_URGENTE", custo_unitario=40, tempo_horas=15),
                # CD_RAPIDO entrega em 6h para o cliente urgente
                RotaMalha(id="R3", origem="CD_RAPIDO", destino="CLI_NORMAL", custo_unitario=90, tempo_horas=10),
                RotaMalha(id="R4", origem="CD_RAPIDO", destino="CLI_URGENTE", custo_unitario=110, tempo_horas=6),
            ],
        )
        resposta = processar_otimizacao(pedido)

        # Toda a demanda (200) precisa ser atendida sem frete emergencial
        self.assertAlmostEqual(resposta.otimizado.volume_total_atendido, 200.0)
        self.assertAlmostEqual(resposta.otimizado.volume_emergencia, 0.0)
        # 100% das entregas dentro do SLA
        self.assertAlmostEqual(resposta.otimizado.entregas_no_prazo_pct, 100.0)

        # O CD_BARATO (cap 100) deve ir inteiro para CLI_NORMAL (50*100 = 5000),
        # e o CD_RAPIDO cobre os 20 restantes de CLI_NORMAL (90*20 = 1800) + 80 de CLI_URGENTE (110*80 = 8800)
        # Custo ótimo esperado = 5000 + 1800 + 8800 = 15600
        self.assertAlmostEqual(resposta.otimizado.custo_total, 15600.0, places=1)

    def test_todos_cenarios_prontos_geram_economia_real(self) -> None:
        cenarios = listar_cenarios_prontos()
        self.assertGreaterEqual(len(cenarios), 3)

        for cid, pedido in cenarios.items():
            res = processar_otimizacao(pedido)
            self.assertLess(
                res.otimizado.custo_total,
                res.antes.custo_total,
                msg=f"Cenário {cid} deveria reduzir custo frente à heurística.",
            )
            self.assertGreater(res.comparativo.economia_pct, 5.0)
            self.assertLessEqual(
                res.monte_carlo.otimizado.p95,
                res.monte_carlo.antes.p95,
                msg=f"Cenário {cid} deveria proteger o P95 na simulação de Monte Carlo.",
            )

    def test_csv_exportacao_e_importacao_formato_excel_br(self) -> None:
        cenario = listar_cenarios_prontos()["malha-industrial-sudeste-sul"]
        csv_padrao = exportar_cenario_csv(cenario)
        reimportado = importar_cenario_csv(csv_padrao)
        self.assertEqual(len(reimportado.nos), len(cenario.nos))
        self.assertEqual(len(reimportado.rotas), len(cenario.rotas))

        # Simula planilha salva no Excel em Português (separador ';' e decimal ',')
        csv_ptbr = (
            "secao;id;nome;tipo;capacidade;demanda;prazo_max_horas;variacao_demanda_pct;"
            "origem;destino;custo_unitario;tempo_horas;capacidade_rota;mao_dupla\n"
            "NO;CD1;CD Sudeste;cd;500;0;24;15;;;;;;\n"
            "NO;CL1;Cliente Sul;cliente;0;250,5;18;12,5;;;;;;\n"
            "ROTA;R1;;;;;;;CD1;CL1;95,75;10,5;400;sim\n"
        )
        pedido_br = importar_cenario_csv(csv_ptbr)
        self.assertAlmostEqual(pedido_br.nos[1].demanda, 250.5)
        self.assertAlmostEqual(pedido_br.rotas[0].custo_unitario, 95.75)
        self.assertTrue(pedido_br.rotas[0].mao_dupla)

    def test_endpoints_api_fastapi(self) -> None:
        r_health = self.client.get("/api/health")
        self.assertEqual(r_health.status_code, 200)

        r_scen = self.client.get("/api/scenarios")
        self.assertEqual(r_scen.status_code, 200)
        dados_cenarios = r_scen.json()
        primeiro = next(iter(dados_cenarios.values()))

        r_opt = self.client.post("/api/optimize", json=primeiro)
        self.assertEqual(r_opt.status_code, 200)
        corpo = r_opt.json()
        self.assertIn("comparativo", corpo)
        self.assertIn("monte_carlo", corpo)
        self.assertEqual(len(corpo["monte_carlo"]["histograma"]["faixas_labels"]), 18)

        r_tpl = self.client.get("/api/template-csv")
        self.assertEqual(r_tpl.status_code, 200)

        r_up = self.client.post(
            "/api/upload-csv",
            json={"conteudo_csv": r_tpl.text, "nome_arquivo": "teste.csv"},
        )
        self.assertEqual(r_up.status_code, 200)

        # Verifica se o FastAPI entrega o front-end compilado na raiz (modo produção/Render)
        r_root = self.client.get("/")
        self.assertEqual(r_root.status_code, 200)
        self.assertIn("OptiRoute Engine", r_root.text)


if __name__ == "__main__":
    unittest.main()
