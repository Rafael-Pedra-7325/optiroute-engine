from email.parser import BytesParser
from email.policy import default as email_default_policy
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from .csv_handler import exportar_cenario_csv, importar_cenario_csv
from .engine import processar_otimizacao
from .scenarios import listar_cenarios_prontos
from .schemas import PayloadCSVTexto, PedidoOtimizacao, RespostaOtimizacao

app = FastAPI(
    title="OptiRoute Engine API",
    description=(
        "Motor de otimização logística com Algoritmo de Dijkstra, Programação Linear (HiGHS) "
        "e Simulação de Monte Carlo sob incerteza de demanda."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "servico": "OptiRoute Engine"}


@app.get("/api/scenarios")
def obter_cenarios() -> dict[str, PedidoOtimizacao]:
    return listar_cenarios_prontos()


@app.post("/api/optimize", response_model=RespostaOtimizacao)
def otimizar_malha(pedido: PedidoOtimizacao) -> RespostaOtimizacao:
    try:
        return processar_otimizacao(pedido)
    except ValueError as erro:
        raise HTTPException(status_code=400, detail=str(erro)) from erro


@app.get("/api/template-csv", response_class=PlainTextResponse)
def baixar_modelo_csv(cenario_id: str = "malha-industrial-sudeste-sul") -> PlainTextResponse:
    cenarios = listar_cenarios_prontos()
    escolhido = cenarios.get(cenario_id) or next(iter(cenarios.values()))
    conteudo = exportar_cenario_csv(escolhido)
    return PlainTextResponse(
        content=conteudo,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="modelo_{cenario_id}.csv"'
        },
    )


@app.post("/api/export-csv", response_class=PlainTextResponse)
def exportar_csv_personalizado(pedido: PedidoOtimizacao) -> PlainTextResponse:
    conteudo = exportar_cenario_csv(pedido)
    return PlainTextResponse(
        content=conteudo,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="malha_optiroute.csv"'},
    )


def _decodificar_bytes_csv(dados: bytes) -> str:
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("latin-1")


def _extrair_csv_da_requisicao(content_type: str, corpo: bytes) -> tuple[str, str]:
    """Suporta envio de CSV tanto em JSON quanto em multipart/form-data ou text/csv puro."""
    ct_lower = content_type.lower()

    if "application/json" in ct_lower:
        payload = PayloadCSVTexto.model_validate_json(corpo)
        nome = Path(payload.nome_arquivo).stem.replace("_", " ").strip() or "Malha Importada"
        return payload.conteudo_csv, nome

    if "multipart/form-data" in ct_lower:
        cabecalho = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
        msg = BytesParser(policy=email_default_policy).parsebytes(cabecalho + corpo)
        for parte in msg.iter_parts():
            nome_arq = parte.get_filename()
            if nome_arq or parte.get_content_type() in {"text/csv", "application/vnd.ms-excel", "text/plain"}:
                conteudo_bytes = parte.get_payload(decode=True) or b""
                titulo = Path(nome_arq or "Malha CSV").stem.replace("_", " ").strip()
                return _decodificar_bytes_csv(conteudo_bytes), titulo or "Malha CSV"
        raise ValueError("Nenhum arquivo CSV foi encontrado no envio.")

    return _decodificar_bytes_csv(corpo), "Malha Importada via CSV"


@app.post("/api/upload-csv", response_model=RespostaOtimizacao)
async def upload_e_otimizar_csv(request: Request) -> RespostaOtimizacao:
    try:
        corpo = await request.body()
        content_type = request.headers.get("content-type", "text/csv")
        texto_csv, nome_cenario = _extrair_csv_da_requisicao(content_type, corpo)
        pedido = importar_cenario_csv(texto_csv, nome_cenario=f"CSV: {nome_cenario}")
        return processar_otimizacao(pedido)
    except (ValueError, ValidationError) as erro:
        raise HTTPException(status_code=400, detail=str(erro)) from erro


# Servir o front-end React compilado automaticamente em produção (Docker / Render)
DIRETORIOS_FRONT = [
    Path(__file__).resolve().parent.parent.parent / "frontend" / "dist",
    Path(__file__).resolve().parent.parent / "static",
]

DIR_ATIVO = next((d for d in DIRETORIOS_FRONT if (d / "index.html").exists()), None)

if DIR_ATIVO is not None:
    pasta_assets = DIR_ATIVO / "assets"
    if pasta_assets.exists():
        app.mount("/assets", StaticFiles(directory=str(pasta_assets)), name="assets")

    @app.get("/{caminho_spa:path}", include_in_schema=False)
    def servir_spa(caminho_spa: str):
        if caminho_spa.startswith("api/"):
            raise HTTPException(status_code=404, detail="Rota de API não encontrada.")
        arquivo_candidato = (DIR_ATIVO / caminho_spa).resolve()
        if (
            caminho_spa
            and arquivo_candidato.is_file()
            and DIR_ATIVO.resolve() in arquivo_candidato.parents
        ):
            return FileResponse(str(arquivo_candidato))
        return FileResponse(str(DIR_ATIVO / "index.html"))
else:

    @app.get("/")
    def raiz_api() -> dict[str, str]:
        return {
            "servico": "OptiRoute Engine",
            "status": "online",
            "documentacao": "/docs",
        }
