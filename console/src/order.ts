/** The rows whose ids were on screen stay where they were, new ones come below. No ids: the order as it came. */
export function keepPlaces<T extends { ndr_id: string }>(rows: T[], shown: string[]): T[] {
  const place = (row: T) => (shown.includes(row.ndr_id) ? shown.indexOf(row.ndr_id) : shown.length)
  return [...rows].sort((a, b) => place(a) - place(b))
}
