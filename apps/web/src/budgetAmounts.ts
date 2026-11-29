/** Exact decimal to integer millionths, bounded for safe JS integers. */
export function parseBudgetUsd(value: string): number | null {
  const match = /^(0|[1-9]\d{0,6})(?:\.(\d{1,6}))?$/.exec(value.trim());
  if (!match) return null;
  const amount = Number(match[1]) * 1_000_000 + Number((match[2] ?? '').padEnd(6, '0'));
  return amount <= 1_000_000_000_000 ? amount : null;
}
export function formatBudgetUsd(amount: number): string {
  const whole = Math.floor(amount / 1_000_000);
  const fraction = String(amount % 1_000_000).padStart(6, '0').replace(/0+$/, '');
  return fraction ? `${whole}.${fraction}` : String(whole);
}

export function formatModelAmount(amount: number | null | undefined, currency?: 'USD'|'codex_credit'): string {
  if (amount == null) return 'Unavailable';
  const decimal = formatBudgetUsd(amount);
  return currency === 'codex_credit' ? `${decimal} Codex credits` : `$${decimal}`;
}
