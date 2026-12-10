import type {InsightCard, QueryResultPage} from '../api';

/** Conservative chart projection: exactly one category and one nonnegative measure. */
export function chartPoints(page: QueryResultPage | null) {
  if (!page || page.columns.length !== 2 || page.rows.length === 0 || page.rows.length > 20) return [];
  const points = page.rows.map(row => ({label: String(row[0] ?? ''), value: typeof row[1] === 'number' ? row[1] : typeof row[1] === 'string' && /^-?\d+(\.\d+)?$/.test(row[1]) ? Number(row[1]) : NaN}));
  if (points.some(point => !Number.isFinite(point.value) || point.value < 0 || !point.label)) return [];
  return points;
}

/** Describe only a complete, unambiguous comparison of returned values. */
export function resultObservation(page: QueryResultPage | null, truncated: boolean) {
  if (!page || truncated || page.offset !== 0 || page.has_more ||
      page.rows.length !== page.total_row_count) return null;
  const points = chartPoints(page);
  if (points.length < 2 || new Set(points.map(point => point.label)).size !== points.length) return null;
  const highest = Math.max(...points.map(point => point.value));
  const leaders = points.filter(point => point.value === highest);
  if (leaders.length !== 1) return null;
  const measure = page.columns[1].replaceAll('_', ' ');
  return `${leaders[0].label} has the highest ${measure} among the returned groups (${highest.toLocaleString(undefined, {maximumSignificantDigits: 17})}).`;
}

export function previewMetric(item: InsightCard) {
  if (!item.preview.length || item.truncated || item.preview.length !== item.row_count) return null;
  const peak = Math.max(...item.preview.map(([, value]) => value));
  return (
    'Peak ' +
    item.columns[item.record.chart.measure].replaceAll('_', ' ') +
    ' · ' +
    peak.toLocaleString(undefined, {maximumSignificantDigits: 17})
  );
}
