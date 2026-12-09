export function stateLabel(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, (l) => l.toUpperCase());
}
export function duration(ms: number | null) {
  return ms === null ? '—' : ms < 1000 ? ms + ' ms' : (ms / 1000).toFixed(2) + ' s';
}
