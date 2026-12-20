/** Short month names, for "Nov22" in PDF file names and "Aug 2026" on provider cards. */
export const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "2026-08-13" → "Aug 2026"; anything else is returned as is. */
export function formatMonth(date: string) {
  const [year, month] = date.split('-').map(Number);
  return month >= 1 && month <= 12 ? `${MONTHS[month - 1]} ${year}` : date;
}
