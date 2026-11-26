/**
 * Rates are stored as fractions ("0.0658") and edited as percents ("6,58"). The conversion only moves the
 * decimal point on the text, so no floating-point rounding can creep in. Display/input only.
 */
function shift(value: string, places: number): string {
  const text = value.trim().replace(",", ".");
  if (!/^\d*\.?\d*$/.test(text) || text === "" || text === ".") return value.trim();
  const [whole, fraction = ""] = text.split(".");
  let digits = whole + fraction;
  let point = whole.length + places;
  if (point < 0) {
    digits = "0".repeat(-point) + digits;
    point = 0;
  }
  if (point > digits.length) digits += "0".repeat(point - digits.length);
  const integer = (digits.slice(0, point) || "0").replace(/^0+(?=\d)/, "");
  const decimals = digits.slice(point).replace(/0+$/, "");
  return decimals ? `${integer}.${decimals}` : integer;
}

/** "0.0658" → "6.58" */
export const fractionToPercent = (fraction: string) => shift(fraction, 2);

/** "6,58" → "0.0658" */
export const percentToFraction = (percent: string) => shift(percent, -2);
