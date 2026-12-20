import type { PedidoOtimizacao, RespostaOtimizacao } from "./types";

const API_BASE = import.meta.env.VITE_API_URL
  ? String(import.meta.env.VITE_API_URL).replace(/\/$/, "")
  : "";

async function tratarResposta<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let mensagem = `Erro ${resp.status} ao comunicar com o servidor.`;
    try {
      const erroJson = await resp.json();
      if (erroJson?.detail) {
        mensagem =
          typeof erroJson.detail === "string"
            ? erroJson.detail
            : JSON.stringify(erroJson.detail);
      }
    } catch {
      const texto = await resp.text();
      if (texto) mensagem = texto;
    }
    throw new Error(mensagem);
  }
  return resp.json() as Promise<T>;
}

export async function buscarCenariosProntos(): Promise<
  Record<string, PedidoOtimizacao>
> {
  const resp = await fetch(`${API_BASE}/api/scenarios`);
  return tratarResposta<Record<string, PedidoOtimizacao>>(resp);
}

export async function rodarOtimizacao(
  pedido: PedidoOtimizacao
): Promise<RespostaOtimizacao> {
  const resp = await fetch(`${API_BASE}/api/optimize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(pedido),
  });
  return tratarResposta<RespostaOtimizacao>(resp);
}

export async function enviarArquivoCSV(
  arquivo: File
): Promise<RespostaOtimizacao> {
  const conteudo_csv = await arquivo.text();
  const resp = await fetch(`${API_BASE}/api/upload-csv`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      conteudo_csv,
      nome_arquivo: arquivo.name,
    }),
  });
  return tratarResposta<RespostaOtimizacao>(resp);
}

export async function baixarCSVAtual(pedido: PedidoOtimizacao): Promise<void> {
  const resp = await fetch(`${API_BASE}/api/export-csv`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(pedido),
  });
  if (!resp.ok) {
    throw new Error("Não foi possível gerar o arquivo CSV.");
  }
  const texto = await resp.text();
  const blob = new Blob(["\uFEFF" + texto], {
    type: "text/csv;charset=utf-8;",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const slug = pedido.nome_cenario
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");
  link.href = url;
  link.download = `${slug || "malha_optiroute"}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
