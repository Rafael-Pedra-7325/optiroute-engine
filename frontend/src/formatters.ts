const formatadorMoeda = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  maximumFractionDigits: 0,
});

const formatadorMoedaDecimal = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const formatadorNumero = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 1,
});

export function formatarMoeda(valor: number, comCentavos = false): string {
  return comCentavos
    ? formatadorMoedaDecimal.format(valor)
    : formatadorMoeda.format(valor);
}

export function formatarNumero(valor: number): string {
  return formatadorNumero.format(valor);
}

export function formatarPct(valor: number, casas = 1): string {
  return `${valor.toFixed(casas).replace(".", ",")}%`;
}
