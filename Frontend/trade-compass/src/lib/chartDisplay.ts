/** True when a value is safe to show as a price (avoids hiding 0 via truthiness checks). */
export function isDisplayablePrice(n: unknown): n is number {
  return typeof n === "number" && Number.isFinite(n);
}
