# OptiRoute Engine — Otimização Logística e Simulação de Risco

Aplicação web para resolver problemas reais de distribuição logística usando **Teoria de Grafos (Dijkstra)**, **Programação Linear** e **Simulação de Monte Carlo**.

A ideia do projeto é simples: em vez de decidir entregas no improviso ou olhar apenas para rotas diretas numa planilha, o sistema encontra os caminhos mais baratos na malha, divide as cargas respeitando limites de estoque e prazo de entrega, e depois testa o plano em milhares de cenários com variação de demanda para medir a chance real de atraso.

---

## O que o sistema faz

1. **Cadastro da malha ou upload de CSV**
   - Você pode cadastrar **Centros de Distribuição (CDs)**, **Hubs intermediários** e **Clientes** direto pelo formulário na tela ou subir uma planilha `.csv` (compatível inclusive com CSV salvo pelo Excel em português, usando `;` e vírgula decimal).
   - O sistema já traz **3 cenários prontos** inspirados em operações industriais e portuárias para testar em um clique.

2. **Caminhos mínimos com Algoritmo de Dijkstra**
   - A rede logística é montada como um grafo ponderado (com pesos de custo por unidade e tempo de viagem).
   - O algoritmo de **Dijkstra** descobre quando vale mais a pena consolidar carga passando por um hub intermediário em vez de pagar caro numa rota direta, além de buscar rotas rápidas quando o prazo do cliente é curto.

3. **Alocação ótima com Programação Linear (SciPy / HiGHS)**
   - Calcula quanto cada CD deve enviar por cada caminho para **gastar o menor valor possível**, respeitando ao mesmo tempo:
     - **Demanda**: 100% do pedido de cada cliente atendido;
     - **Capacidade**: limite de estoque dos CDs e limite físico de cada trecho da estrada;
     - **Tempo (SLA)**: prazo máximo em horas aceito por cada destino.

4. **Simulação de Monte Carlo e Estatística Descritiva**
   - Na prática, os pedidos oscilam e o trânsito atrasa. O back-end sorteia milhares de rodadas variando a demanda dos clientes e o tempo das estradas para comparar o risco de atraso, a média, mediana, desvio padrão, coeficiente de variação e o custo em dia crítico (**Percentil P95**).

5. **Painel visual comparando "Antes" vs. "Otimizado"**
   - Compara uma **heurística simples** (alocação tradicional dando preferência a rotas diretas por ordem de pedido) contra a **solução otimizada**, mostrando no **React + Chart.js** a economia gerada, o uso de capacidade dos CDs, o mapa animado das rotas e a curva de distribuição dos custos.

---

## Tecnologias usadas

- **Back-end:** Python, FastAPI, Pydantic, NumPy, SciPy (`linprog` com solver HiGHS)
- **Matemática aplicada:** Programação Linear, Algoritmo de Dijkstra (grafos ponderados), Simulação de Monte Carlo e Estatística Descritiva
- **Front-end:** TypeScript, React, Vite, Chart.js (`react-chartjs-2`) e visualização interativa em SVG
- **Infra e Qualidade:** Testes automatizados (`pytest` / `unittest`), Docker (build multi-stage), `render.yaml` e GitHub Actions (CI/CD)

---

## Estrutura de pastas

```text
optiroute-engine/
├── backend/
│   ├── app/
│   │   ├── graph_dijkstra.py   # Grafo ponderado e busca de caminhos mínimos (Dijkstra)
│   │   ├── optimizer_lp.py     # Heurística base ("Antes") e Programação Linear ("Otimizado")
│   │   ├── monte_carlo.py      # Simulação estocástica e estatística descritiva
│   │   ├── csv_handler.py      # Importação e exportação de planilhas CSV
│   │   ├── scenarios.py        # Cenários industriais prontos para teste
│   │   ├── engine.py           # Orquestração completa dos cálculos
│   │   ├── schemas.py          # Modelos de dados e validações Pydantic
│   │   └── main.py             # Rotas da API FastAPI e servidor do front-end em produção
│   ├── tests/
│   │   └── test_optiroute.py   # Testes automatizados da matemática, CSV e API
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         # Mapa do grafo, gráficos Chart.js, editor de dados e explicação
│   │   ├── App.tsx             # Painel principal
│   │   ├── api.ts              # Comunicação tipada com o FastAPI
│   │   └── types.ts            # Interfaces TypeScript
│   └── package.json
├── exemplos/
│   └── malha_sudeste_sul.csv   # Planilha de exemplo pronta para upload
├── .github/workflows/ci.yml    # Pipeline CI/CD rodando testes Python, TypeScript e Docker
├── Dockerfile                  # Build multi-stage (Node compila React -> Python serve tudo)
├── docker-compose.yml
└── render.yaml                 # Configuração pronta para hospedar no Render
```

---

## Como rodar na sua máquina

### Opção 1: Com Docker (mais prático)

```bash
docker compose up --build
```

Depois é só abrir **`http://localhost:8000`**.

### Opção 2: Rodando Python e React separados (modo desenvolvimento)

**1. Subir a API (Back-end):**

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```

**2. Subir o Painel (Front-end) em outro terminal:**

```bash
cd frontend
npm install
npm run dev
```

Abra **`http://localhost:5173`** (o Vite já redireciona as chamadas `/api` para a porta `8000`).  
A documentação interativa do FastAPI fica disponível em **`http://localhost:8000/docs`**.

### Rodando os testes automatizados

```bash
pytest backend/tests -v
# ou apenas com a biblioteca padrão:
python -m unittest discover -s backend/tests -v
```

---

## Como hospedar no Render (Gratuito)

O projeto já está preparado para rodar tudo em **um único Web Service** no Render usando o `Dockerfile` multi-stage (o FastAPI serve tanto a API `/api/*` quanto o painel React compilado, evitando problemas de CORS):

1. Suba este projeto para um repositório no seu **GitHub**.
2. Crie ou acesse sua conta no [Render](https://dashboard.render.com/).
3. Clique em **New +** e escolha **Blueprint** (ou **Web Service**):
   - **Pelo Blueprint:** selecione o repositório; o Render vai ler o arquivo `render.yaml` automaticamente e publicar o serviço.
   - **Pelo Web Service comum:** conecte o repositório, deixe o **Runtime** como `Docker` e escolha o plano **Free**. Não precisa configurar nenhuma variável obrigatória — o servidor já usa a porta `$PORT` fornecida pelo Render e possui verificação de saúde em `/api/health`.
