export function formatPct(value: number | null | undefined, digits = 2, signed = true): string {
  if (value == null || !Number.isFinite(value)) return "—";
  const pct = value * 100;
  const body = Math.abs(pct).toFixed(digits);
  if (!signed) return `${body}%`;
  if (pct > 0) return `+${body}%`;
  if (pct < 0) return `−${body}%`;
  return `${body}%`;
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value == null || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}${Math.abs(value).toFixed(digits)}`;
}

export function formatMoney(value: number, digits = 0, signed = false): string {
  if (!Number.isFinite(value)) return "—";
  const sign = signed ? (value > 0 ? "+" : value < 0 ? "−" : "") : value < 0 ? "−" : "";
  const [whole, frac] = Math.abs(value).toFixed(digits).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return digits > 0 ? `${sign}${grouped}.${frac}` : `${sign}${grouped}`;
}

export function formatPrice(value: number): string {
  const digits = value >= 1000 ? 2 : value >= 1 ? 4 : 6;
  const [whole, frac] = value.toFixed(digits).split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${grouped}.${frac}`;
}

export function returnClass(value: number | null | undefined): string {
  if (value == null || value === 0) return "text-ink";
  return value > 0 ? "text-up" : "text-down";
}
