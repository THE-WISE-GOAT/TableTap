/**
 * Nepali mobile numbers for takeaway pickup.
 *
 * Diners type `9812345678`, `+977 9812345678` or `0981-234-5678`. One canonical
 * 10-digit local form is sent to the API; the backend applies the same rule.
 */

const MOBILE = /^9[678]\d{8}$/;

export function normalizeNepaliMobile(value: string): string | null {
  let digits = value.replace(/\D+/g, "");
  if (digits.startsWith("00977")) digits = digits.slice(5);
  else if (digits.startsWith("977") && digits.length === 13) digits = digits.slice(3);
  if (digits.length === 11 && digits.startsWith("0")) digits = digits.slice(1);
  return MOBILE.test(digits) ? digits : null;
}

export function isValidNepaliMobile(value: string): boolean {
  return normalizeNepaliMobile(value) !== null;
}
