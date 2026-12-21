export function money(locale: string, minor: string, currency: string) {
  const cents = BigInt(minor);
  const magnitude = cents < 0n ? -cents : cents;
  const units = magnitude / 100n;
  // Use a signed placeholder for sub-unit amounts to retain locale sign placement.
  const signed = cents === 0n ? 0n : (cents < 0n ? -1n : 1n) * (units || 1n);
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency,
    signDisplay: "exceptZero",
  })
    .formatToParts(signed)
    .map((part) => {
      if (part.type === "fraction")
        return String(magnitude % 100n).padStart(2, "0");
      if (part.type === "integer" && !units) return "0";
      return part.value;
    })
    .join("");
}
export function minorUnits(input: string) {
  if (!/^\d{1,17}([.,]\d{1,2})?$/.test(input)) return null;
  const [whole, fraction = ""] = input.split(/[.,]/);
  const amount = BigInt(whole + fraction.padEnd(2, "0"));
  return amount <= 2n ** 63n ? String(amount) : null;
}
export function day(locale: string, value: string | null) {
  return value
    ? new Intl.DateTimeFormat(locale, { timeZone: "UTC" }).format(
        new Date(value),
      )
    : "—";
}
