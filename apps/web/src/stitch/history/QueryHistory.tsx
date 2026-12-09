import {useEffect, useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Text, Heading} from '@astryxdesign/core/Text';
import {TextInput} from '@astryxdesign/core/TextInput';
import {Icon} from '@astryxdesign/core/Icon';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {CircleCheck, CircleAlert, Layers, Search, PanelRight, Ellipsis} from 'lucide-react';
import {getHistory, type HistoryPage, type HistoryItem} from '../../api';
import {WORKSPACE_ID} from '../../useCsvJourney';
import {surface} from '../schemaStyles';
import {HistoryDetail, type OpenHistorical} from './HistoryDetail';

import {stateLabel, duration} from './historyDisplay';
import {Status} from './HistoryStatus';
const emptyFilters = {
  search: '',
  source: '',
  state: '',
  kind: '',
  order: 'newest',
  range: '',
  since: '',
  until: '',
};
function Choice({
  name,
  value,
  onChange,
  options,
}: {
  name: string;
  value: string;
  onChange: (s: string) => void;
  options: [string, string][];
}) {
  return (
    <select
      aria-label={name}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{
        ...surface,
        padding: 'var(--spacing-2)',
        maxWidth: '100%',
        font: 'inherit',
        fontSize: '0.85rem',
      }}
    >
      {options.map(([id, text]) => (
        <option key={id} value={id}>
          {text}
        </option>
      ))}
    </select>
  );
}
const cell = {
  padding: 'var(--spacing-3) var(--spacing-2)',
  borderBottom: 'var(--stitch-border)',
  textAlign: 'left',
  fontSize: '0.82rem',
} as const;

export default function QueryHistory({onOpen}: {onOpen: OpenHistorical}) {
  const compact = useMediaQuery('(max-width: 1099px)');
  const [filters, setFilters] = useState(emptyFilters),
    [input, setInput] = useState('');
  const [data, setData] = useState<HistoryPage | null>(null),
    [responseError, setError] = useState(''),
    [resolved, setResolved] = useState(''),
    [reload, retry] = useState(0);
  const [cursors, setCursors] = useState(['']),
    [selected, select] = useState(''),
    [details, showDetails] = useState(!compact);
  const cursor = cursors.at(-1) ?? '';
  const requestKey = JSON.stringify([filters, cursor, reload]);
  const loading = resolved !== requestKey;
  const error = loading ? '' : responseError;
  function update(k: keyof typeof filters, v: string) {
    setCursors(['']);
    setFilters((old) => ({...old, [k]: v}));
  }
  useEffect(() => {
    const timer = setTimeout(() => {
      if (input !== filters.search) update('search', input);
    }, 240);
    return () => clearTimeout(timer);
  }, [input, filters.search]);
  useEffect(() => {
    const abort = new AbortController();
    const {range, ...params} = filters;
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== ''));
    if (range && range !== 'custom') {
      const start = new Date();
      start.setUTCDate(start.getUTCDate() - Number(range) + 1);
      qs.set('since', start.toISOString().slice(0, 10));
      qs.delete('until');
    } else if (range !== 'custom') {
      qs.delete('since');
      qs.delete('until');
    }
    qs.set('limit', '5');
    if (cursor) qs.set('cursor', cursor);
    getHistory(WORKSPACE_ID, qs, abort.signal)
      .then((result) => {
        if (abort.signal.aborted) return;
        setData(result);
        setError('');
        select((old) =>
          result.items.some((r) => r.session_id === old) ? old : (result.items[0]?.session_id ?? ''),
        );
      })
      .catch((e) => {
        if (!abort.signal.aborted) setError(e.message);
      })
      .finally(() => {
        if (!abort.signal.aborted) setResolved(requestKey);
      });
    return () => abort.abort();
  }, [filters, cursor, requestKey]);
  const item = data?.items.find((i) => i.session_id === selected);
  function pick(row: HistoryItem) {
    select(row.session_id);
    showDetails(true);
    if (compact) requestAnimationFrame(() => document.getElementById('history-detail')?.focus());
  }
  const stats = [
    ['All queries', data?.total, 'blue', Layers],
    ['Successful queries', data?.succeeded, 'sage', CircleCheck],
    ['Failed queries', data?.failed, 'peach', CircleAlert],
  ] as const;
  return (
    <VStack role="main" gap={0} style={{flex: 1, minWidth: 0}}>
      <VStack
        gap={4}
        style={{padding: 'var(--spacing-5) var(--spacing-8)', borderBottom: 'var(--stitch-border)'}}
      >
        <HStack wrap="wrap" hAlign="between" vAlign="end">
          <VStack gap={1}>
            <Heading
              level={1}
              style={{
                fontFamily: 'var(--font-family-heading)',
                fontSize: 'var(--schema-title)',
                fontWeight: 400,
              }}
            >
              Query history
            </Heading>
            <Text type="supporting">
              Revisit your questions, review generated SQL and continue exploring.
            </Text>
          </VStack>
          <Button
            label="Details"
            size="sm"
            icon={<Icon icon={PanelRight} size="sm" />}
            aria-expanded={details}
            onClick={() => showDetails(!details)}
          />
        </HStack>
        <HStack gap={3} wrap="wrap">
          {stats.map(([label, count, color, icon]) => (
            <HStack
              key={label}
              gap={3}
              vAlign="center"
              style={{
                ...surface,
                background: `var(--workspace-card-${color})`,
                padding: 'var(--spacing-4)',
                flex: '1 1 9rem',
              }}
            >
              <VStack
                style={{...surface, padding: 'var(--spacing-2)', color: `var(--stitch-icon-${color})`}}
              >
                <Icon icon={icon} size="sm" />
              </VStack>
              <VStack gap={0}>
                <Text type="supporting">{label}</Text>
                <Text weight="medium" style={{fontSize: '1.15rem'}}>
                  {error ? '—' : (count ?? '—')}
                </Text>
              </VStack>
              {data && !error && (
                <Text type="supporting" style={{marginLeft: 'auto'}}>
                  {color === 'blue'
                    ? 'All time'
                    : color === 'sage'
                      ? data.total
                        ? ((100 * data.succeeded) / data.total).toFixed(1) + '% rate'
                        : '—'
                      : data.failed
                        ? 'Needs review'
                        : 'No failures'}
                </Text>
              )}
            </HStack>
          ))}
        </HStack>
      </VStack>
      <HStack
        gap={0}
        vAlign="start"
        style={{minWidth: 0, flex: 1, flexDirection: compact ? 'column' : 'row'}}
      >
        <VStack gap={4} style={{flex: 1, minWidth: 0, width: '100%', padding: 'var(--spacing-6)'}}>
          <HStack wrap="wrap" gap={2} vAlign="center">
            <TextInput
              label="Search query history"
              isLabelHidden
              placeholder="Search by natural-language question or SQL"
              width={compact ? '100%' : '20rem'}
              startIcon={Search}
              value={input}
              onChange={setInput}
            />
            <Choice
              name="Data source"
              value={filters.source}
              onChange={(v) => update('source', v)}
              options={[['', 'All sources'], ...Object.entries(data?.sources ?? {})]}
            />
            <Choice
              name="Execution status"
              value={filters.state}
              onChange={(v) => update('state', v)}
              options={[
                ['', 'All statuses'],
                ...[
                  'succeeded',
                  'failed',
                  'awaiting_approval',
                  'blocked',
                  'abstained',
                  'needs_clarification',
                  'executing',
                ].map((s): [string, string] => [s, stateLabel(s)]),
              ]}
            />
            <Choice
              name="Query type"
              value={filters.kind}
              onChange={(v) => update('kind', v)}
              options={[
                ['', 'All types'],
                ['AI Analysis', 'AI Analysis'],
                ['SQL Studio', 'SQL Studio'],
              ]}
            />
            <Choice
              name="Date range"
              value={filters.range}
              onChange={(v) => update('range', v)}
              options={[
                ['', 'All dates'],
                ['7', 'Last 7 days'],
                ['30', 'Last 30 days'],
                ['custom', 'Custom dates'],
              ]}
            />
            {filters.range === 'custom' &&
              (['since', 'until'] as const).map((k) => (
                <label key={k}>
                  {k === 'since' ? 'From' : 'Through'}{' '}
                  <input type="date" value={filters[k]} onChange={(e) => update(k, e.target.value)} />
                </label>
              ))}
          </HStack>
          {error ? (
            <VStack role="alert">
              <Text>Could not load query history. {error}</Text>
              <Button label="Retry history" onClick={() => retry((i) => i + 1)} />
            </VStack>
          ) : loading ? (
            <Text role="status">Loading query history…</Text>
          ) : !data?.items.length ? (
            <VStack gap={2} style={{...surface, padding: 'var(--spacing-8)'}}>
              <Heading level={2}>{data?.total ? 'No matching queries' : 'No query history yet'}</Heading>
              <Text>
                {data?.total
                  ? 'Try a different search or filter.'
                  : 'Ask a question or review a query in SQL Studio to start your history.'}
              </Text>
              {data?.total ? (
                <Button
                  label="Reset filters"
                  onClick={() => {
                    setInput('');
                    setFilters(emptyFilters);
                    setCursors(['']);
                  }}
                />
              ) : (
                <Button label="Open workspace" href="#ask" />
              )}
            </VStack>
          ) : (
            <VStack gap={0} style={{...surface, minWidth: 0}}>
              <VStack
                style={{overflowX: 'auto'}}
                tabIndex={0}
                role="region"
                aria-label="Scrollable history table"
              >
                <table aria-label="Query history" style={{width: '100%', borderCollapse: 'collapse'}}>
                  <thead>
                    <tr>
                      {['Question / SQL query', 'Type', 'Database', 'Status', 'Duration'].map((s) => (
                        <th key={s} scope="col" style={cell}>
                          {s}
                        </th>
                      ))}
                      <th
                        style={cell}
                        aria-sort={filters.order === 'newest' ? 'descending' : 'ascending'}
                      >
                        <Button
                          size="sm"
                          variant="ghost"
                          label={filters.order === 'newest' ? 'Executed ↓' : 'Executed ↑'}
                          onClick={() =>
                            update('order', filters.order === 'newest' ? 'oldest' : 'newest')
                          }
                        />
                      </th>
                      <th scope="col" style={cell}>
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((row) => (
                      <tr
                        key={row.session_id}
                        style={{
                          height: '3.6rem',
                          background:
                            row.session_id === selected && details
                              ? 'var(--workspace-card-blue)'
                              : undefined,
                        }}
                      >
                        <td style={cell}>
                          <button
                            type="button"
                            onClick={() => pick(row)}
                            title={row.title}
                            style={{
                              background: 'transparent',
                              color: 'inherit',
                              font: 'inherit',
                              fontWeight: 600,
                              textAlign: 'left',
                              border: 0,
                              cursor: 'pointer',
                              width: 'min(14rem,40vw)',
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            {row.title}
                          </button>
                        </td>
                        <td style={cell}>{row.kind}</td>
                        <td style={{...cell, maxWidth: '10rem', overflowWrap: 'anywhere'}}>
                          {data.sources[row.source_id]}
                        </td>
                        <td style={cell}>
                          <Status value={row.state} />
                        </td>
                        <td style={cell}>{duration(row.duration_ms)}</td>
                        <td style={cell}>{new Date(row.timestamp).toLocaleString()}</td>
                        <td style={cell}>
                          <Button
                            isIconOnly
                            size="sm"
                            variant="ghost"
                            label={'Actions for ' + row.title}
                            icon={<Icon icon={Ellipsis} size="sm" />}
                            onClick={() => pick(row)}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </VStack>
              <HStack
                gap={2}
                hAlign="between"
                vAlign="center"
                wrap="wrap"
                style={{padding: 'var(--spacing-3)'}}
              >
                <Text type="supporting">
                  {data.matched} matching {data.matched === 1 ? 'query' : 'queries'}
                </Text>
                <HStack gap={1}>
                  <Button
                    size="sm"
                    label="Previous"
                    isDisabled={cursors.length === 1}
                    onClick={() => setCursors((v) => v.slice(0, -1))}
                  />
                  <Text>Page {cursors.length}</Text>
                  <Button
                    size="sm"
                    label="Next"
                    isDisabled={!data.next_cursor}
                    onClick={() => data.next_cursor && setCursors([...cursors, data.next_cursor])}
                  />
                </HStack>
              </HStack>
            </VStack>
          )}
        </VStack>
        {details && item && !loading && !error && (
          <HistoryDetail
            key={item.session_id}
            item={item}
            sourceName={data!.sources[item.source_id]}
            compact={compact}
            close={() => showDetails(false)}
            onOpen={onOpen}
            removed={() => {
              setCursors(['']);
              retry((i) => i + 1);
            }}
          />
        )}
      </HStack>
    </VStack>
  );
}
