import {SaveInsight} from '../insights/InsightForm';
import {useRef, useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Text} from '@astryxdesign/core/Text';
import {Selector} from '@astryxdesign/core/Selector';
import type {QueryResultPage, StudioReview, ScalarValue} from '../../api';
import {reviewedQueryExportUrl} from '../../api';
import {surface} from '../schemaStyles';

function compare(a: ScalarValue, b: ScalarValue) {
  if (a === b) return 0;
  if (a === null) return -1;
  if (b === null) return 1;
  return typeof a === 'number' && typeof b === 'number'
    ? a - b
    : String(a).localeCompare(String(b), undefined, {numeric: true});
}
function chartNumber(value: ScalarValue) {
  if (typeof value === 'number') return value;
  return typeof value === 'string' && /^-?\d+(\.\d+)?$/.test(value) ? Number(value) : NaN;
}
export function StudioResults({
  data,
  review,
  elapsed,
  error,
  onRetry,
}: {
  data: QueryResultPage | null;
  review: StudioReview | null;
  elapsed: number | null;
  error: string;
  onRetry: () => void;
}) {
  const chartRef = useRef<SVGSVGElement>(null);
  const [view, setView] = useState('Results');
  const [sort, setSort] = useState({column: -1, direction: 1});
  const [page, setPage] = useState(0);
  const [type, setType] = useState('Bar');
  const [category, setCategory] = useState('0');
  const [measure, setMeasure] = useState('');
  const columns = data?.columns ?? [];
  const rows = data?.rows ?? [];
  const numeric = columns
    .map((_, i) => i)
    .filter((i) => rows.length && rows.every((row) => Number.isFinite(chartNumber(row[i]))));
  const x = Number(category),
    y = measure === '' ? numeric.find((i) => i !== x) : Number(measure);
  const ordered =
    sort.column < 0
      ? rows
      : [...rows].sort((a, b) => sort.direction * compare(a[sort.column], b[sort.column]));
  const window = ordered.slice(page * 10, page * 10 + 10);
  const chart = y !== undefined && x !== y && numeric.includes(y) && window.length > 0;
  const values = chart ? window.map((row) => chartNumber(row[y!])) : [];
  const min = Math.min(0, ...values),
    max = Math.max(0, ...values);
  const point = (v: number) => 2 + ((v - min) / (max - min || 1)) * 226;
  const h = window.length * 36 + 4;
  const svg = chart ? (
    <svg
      ref={chartRef}
      aria-label={columns[y!] + ' by ' + columns[x]}
      role="img"
      width="100%"
      viewBox={`0 0 235 ${h}`}
    >
      {type === 'Line' && (
        <polyline
          fill="none"
          stroke="var(--stitch-chart-blue)"
          strokeWidth="2"
          points={values.map((v, i) => `${point(v)},${24 + i * 36}`).join(' ')}
        />
      )}
      {window.map((row, i) => (
        <g key={i}>
          <title>
            {String(row[x])} · {values[i]}
          </title>
          <text x="0" y={14 + i * 36} fontSize="13" fill="currentColor">
            {String(row[x] ?? 'NULL').slice(0, 18)}
          </text>
          {type === 'Bar' ? (
            <rect
              x={Math.min(point(0), point(values[i]))}
              y={20 + i * 36}
              width={Math.abs(point(values[i]) - point(0))}
              height="9"
              rx="3"
              fill="var(--stitch-chart-blue)"
              opacity={1 - Math.min(i, 3) * 0.17}
            />
          ) : (
            <circle cx={point(values[i])} cy={24 + i * 36} r="3" fill="var(--stitch-chart-blue)" />
          )}
          <text x="232" y={14 + i * 36} textAnchor="end" fontSize="13" fill="currentColor">
            {values[i].toLocaleString()}
          </text>
        </g>
      ))}
    </svg>
  ) : null;
  const options = columns.map((c, i) => ({label: c, value: String(i)}));
  const q = review?.query;
  return (
    <VStack gap={0} style={{...surface, minWidth: 0}}>
      <HStack
        gap={1}
        wrap="wrap"
        vAlign="center"
        style={{padding: 'var(--spacing-2)', borderBottom: 'var(--stitch-border)'}}
      >
        {['Results', 'Visualization', 'Execution details'].map((v) => (
          <Button
            key={v}
            label={v}
            size="sm"
            variant={v === view ? 'secondary' : 'ghost'}
            aria-pressed={v === view}
            onClick={() => setView(v)}
          />
        ))}
        {data && q && (
          <Button
            label="Export CSV"
            size="sm"
            variant="ghost"
            href={reviewedQueryExportUrl(q.session.workspace_id, q.session.session_id)}
          />
        )}
      </HStack>
      <VStack gap={2} style={{padding: 'var(--spacing-4)', minWidth: 0}}>
        {view === 'Execution details' ? (
          <>
            <Text>Validation · {q?.validation?.disposition ?? 'Awaiting validation'}</Text>
            <Text>Session · {q?.session.state ?? 'Draft'}</Text>
            {q?.candidate && (
              <Text type="supporting" style={{overflowWrap: 'anywhere'}}>
                Revision {q.session.candidate_revision} · {q.candidate.fingerprint}
              </Text>
            )}
            <Text>Tables · {q?.plan?.relation_names.join(', ') || '—'}</Text>
            {review && (
              <Text>
                Bounds · {review.max_rows} rows · {review.timeout_seconds} s
              </Text>
            )}
            {q?.validation?.checks.length ? (
              <Text type="supporting">Checks · {q.validation.checks.join(', ')}</Text>
            ) : null}
            {q?.validation?.warnings.map((w) => (
              <Text key={w}>{w}</Text>
            ))}
            {error && <Text>{error}</Text>}
          </>
        ) : !data ? (
          <Text type="supporting">
            {q?.session.state === 'succeeded'
              ? 'The result page is unavailable.'
              : 'Validate and run a query to see its results.'}
          </Text>
        ) : !rows.length ? (
          <Text>No rows matched this query.</Text>
        ) : (
          <>
            {view === 'Visualization' && (
              <HStack wrap="wrap" gap={2}>
                <Selector
                  label="Chart type"
                  value={type}
                  onChange={setType}
                  options={['Bar', 'Line'].map((v) => ({label: v, value: v}))}
                />
                <Selector
                  label="Category axis"
                  value={category}
                  onChange={(v) => {
                    setCategory(v);
                    setMeasure('');
                  }}
                  options={options}
                />
                {numeric.some((i) => i !== x) && (
                  <Selector
                    label="Measure axis"
                    value={String(y)}
                    onChange={setMeasure}
                    options={numeric.filter((i) => i !== x).map((i) => options[i])}
                  />
                )}
              </HStack>
            )}
            <HStack gap={3} wrap="wrap" vAlign="start">
              {view === 'Results' && (
                <VStack style={{...surface, flex: '3 1 11rem', minWidth: 0, overflowX: 'auto'}}>
                  <table
                    aria-label="Studio results"
                    style={{fontSize: '0.8rem', borderCollapse: 'collapse', textAlign: 'left'}}
                  >
                    <thead>
                      <tr>
                        {columns.map((c, i) => (
                          <th
                            key={i}
                            scope="col"
                            aria-sort={
                              sort.column === i
                                ? sort.direction === 1
                                  ? 'ascending'
                                  : 'descending'
                                : 'none'
                            }
                          >
                            <Button
                              size="sm"
                              variant="ghost"
                              label={c}
                              onClick={() => {
                                setSort({column: i, direction: sort.column === i ? -sort.direction : 1});
                                setPage(0);
                              }}
                            />
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {window.map((row, i) => (
                        <tr key={i}>
                          {row.map((v, j) => (
                            <td
                              key={j}
                              style={{
                                borderTop: 'var(--stitch-border)',
                                padding: 'var(--spacing-2)',
                                overflowWrap: 'anywhere',
                              }}
                            >
                              {String(v ?? 'NULL')}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </VStack>
              )}
              {chart ? (
                <VStack style={{...surface, flex: '2 1 9rem', padding: 'var(--spacing-2)'}}>
                  <Text type="supporting">
                    {columns[y!]} by {columns[x]}
                  </Text>
                  {svg}
                  {view === 'Visualization' && (
                    <Button
                      size="sm"
                      label="Export chart"
                      onClick={() => {
                        if (chartRef.current) downloadChart(chartRef.current);
                      }}
                    />
                  )}
                </VStack>
              ) : (
                view === 'Visualization' && (
                  <Text type="supporting">
                    Choose distinct category and numeric columns for a chart.
                  </Text>
                )
              )}
            </HStack>
            {rows.length > 10 && (
              <HStack gap={2}>
                <Button
                  size="sm"
                  label="Previous page"
                  isDisabled={page === 0}
                  onClick={() => setPage(page - 1)}
                />
                <Text>
                  Page {page + 1} of {Math.ceil(rows.length / 10)}
                </Text>
                <Button
                  size="sm"
                  label="Next page"
                  isDisabled={(page + 1) * 10 >= rows.length}
                  onClick={() => setPage(page + 1)}
                />
              </HStack>
            )}
          </>
        )}
        {q?.session.state === 'succeeded' && !data && (
          <Button label="Reload results" onClick={onRetry} />
        )}
        {q?.session.state==="succeeded"&&<SaveInsight historyView={view} key={q.session.session_id} query={q} chart={{kind:chart?(type==="Line"?"line":"bar"):"table",category:x,measure:y??1,offset:page*10,sort_column:sort.column,descending:sort.direction<0}}/>}
        {q?.result_summary && (
          <Text type="supporting">
            {q.result_summary.row_count} rows returned
            {elapsed !== null ? ` · ${elapsed} ms execution` : ''}
            {q.result_summary.is_truncated ? ' · Row limit reached' : ''}
          </Text>
        )}
      </VStack>
    </VStack>
  );
}

function downloadChart(chart: SVGSVGElement) {
  const copy = chart.cloneNode(true) as SVGSVGElement;
  copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  copy.setAttribute('width', String(chart.viewBox.baseVal.width));
  copy.setAttribute('height', String(chart.viewBox.baseVal.height));
  copy.style.setProperty(
    '--stitch-chart-blue',
    getComputedStyle(chart).getPropertyValue('--stitch-chart-blue'),
  );
  copy.style.color = getComputedStyle(chart).color;
  const url = URL.createObjectURL(
    new Blob([new XMLSerializer().serializeToString(copy)], {type: 'image/svg+xml'}),
  );
  const link = document.createElement('a');
  link.href = url;
  link.download = 'studio-chart.svg';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
