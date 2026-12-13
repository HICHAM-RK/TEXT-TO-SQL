import {InsightPlot} from '../insights/InsightChart';
import {SaveInsight} from '../insights/InsightForm';
import {useEffect, useRef, useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Text, Heading} from '@astryxdesign/core/Text';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {AlertDialog} from '@astryxdesign/core/AlertDialog';
import {Icon} from '@astryxdesign/core/Icon';
import {X} from 'lucide-react';
import {
  getReviewedQuery,
  getReviewedQueryResultPage,
  getReviewedQueryProgress,
  lookupCatalog,
  studioCommand,
  removeHistory,
  type HistoryItem,
  type CsvSourceResponse,
  type ReviewedQueryResponse,
  type QueryResultPage,
} from '../../api';
import {WORKSPACE_ID} from '../../useCsvJourney';
import {ResultChart} from '../ResultChart';
import {resultObservation} from '../chart-data';
import {surface} from '../schemaStyles';
import {duration} from './historyDisplay';
import {Status} from './HistoryStatus';
export type OpenHistorical = (
  source: CsvSourceResponse,
  query: ReviewedQueryResponse,
  studio: boolean,
) => Promise<void>;
export function HistoryDetail({
  item,
  sourceName,
  compact,
  close,
  onOpen,
  removed,
}: {
  item: HistoryItem;
  sourceName: string;
  compact: boolean;
  close: () => void;
  onOpen: OpenHistorical;
  removed: () => void;
}) {
  const [query, setQuery] = useState<ReviewedQueryResponse | null>(null),
    [rows, setRows] = useState<QueryResultPage | null>(null),
    [rowMessage, setRowMessage] = useState(''),
    [failure, setFailure] = useState(''),
    [retry, setRetry] = useState(0);
  const [message, setMessage] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [confirm, ask] = useState(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    let active = true;
    async function load() {
      setError('');
      try {
        const q = await getReviewedQuery(WORKSPACE_ID, item.session_id);
        if (!active) return;
        setQuery(q);
        if (q.session.state === 'succeeded') {
          try {
            const chart = q.presentation;
            const sort = chart?.sort_column ?? -1;
            const offset = chart?.offset ?? 0;
            const result = await getReviewedQueryResultPage(WORKSPACE_ID, item.session_id, sort >= 0 ? 0 : offset, sort >= 0 ? 200 : 10);
            if (sort >= 0) {
              let next = result;
              const all = [...result.rows];
              while (active && next.has_more) {
                next = await getReviewedQueryResultPage(WORKSPACE_ID,item.session_id,all.length,200);
                all.push(...next.rows);
              }
              all.sort((a,b)=>{
                const x=a[sort], y=b[sort];
                const cmp=x===y?0:x===null?-1:y===null?1:typeof x==='number' && typeof y==='number'? x-y : String(x).localeCompare(String(y),undefined,{numeric:true});
                return chart?.descending ? -cmp : cmp;
              });
              result.rows=all.slice(offset,offset+10);
              result.offset=offset;
              result.returned_count=result.rows.length;
              result.has_more=offset+result.rows.length<all.length;
            }
            if (active) setRows(result);
          } catch {
            if (active)
              setRowMessage('Historical result rows are unavailable. The stored summary is retained.');
          }
        } else if (q.session.state === 'failed') {
          const events = await getReviewedQueryProgress(WORKSPACE_ID, item.session_id);
          if (active)
            setFailure(
              events.filter((e) => e.status === 'failed').at(-1)?.displayMessage ??
                'Execution failed. No further error detail was retained.',
            );
        }
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : 'Could not retrieve query details.');
      }
    }
    void load();
    return () => {
      active = false;
      mounted.current = false;
    };
  }, [item.session_id, retry]);
  async function open(action: 'studio' | 'continue' | 'rerun') {
    if (!query || busy) return;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      let source: CsvSourceResponse;
      try {
        source = await lookupCatalog(WORKSPACE_ID, item.source_id);
      } catch {
        throw Error(
          'The original data source is unavailable. Reconnect and review it before starting a new query.',
        );
      }
      if (!mounted.current) return;
      if (!item.catalog_version || source.catalog.version !== item.catalog_version)
        throw Error(
          'The original catalog version is unavailable or has changed. Review the current schema before starting a new query.',
        );
      const next =
        action === 'rerun' && query.candidate
          ? (await studioCommand(source, 'validate', query.candidate.sql)).query
          : query;
      if (mounted.current) await onOpen(source, next, action === 'studio');
    } catch (e) {
      if (mounted.current) setError(e instanceof Error ? e.message : 'Could not open this query.');
    } finally {
      if (mounted.current) setBusy(false);
    }
  }
  async function remove() {
    setBusy(true);
    try {
      await removeHistory(WORKSPACE_ID, item.session_id);
      removed();
    } catch {
      setError('Could not delete the entry. Try again.');
    } finally {
      setBusy(false);
      ask(false);
    }
  }
  const sql = query?.candidate?.sql;
  const insight =
    item.kind === 'AI Analysis'
      ? resultObservation(rows, query?.result_summary?.is_truncated ?? true)
      : null;
  return (
    <VStack
      id="history-detail"
      tabIndex={-1}
      role="complementary"
      aria-label="Query details"
      gap={4}
      style={{
        width: compact ? '100%' : 'min(32%, 24rem)',
        minWidth: 0,
        padding: 'var(--spacing-5)',
        borderLeft: 'var(--stitch-border)',
        alignSelf: 'stretch',
        overflowWrap: 'anywhere',
      }}
    >
      <HStack hAlign="between" vAlign="center">
        <Text weight="medium">Query details</Text>
        <Text type="supporting">Historical record</Text>
        <Button
          label="Close details"
          isIconOnly
          size="sm"
          variant="ghost"
          icon={<Icon icon={X} size="sm" />}
          onClick={close}
        />
      </HStack>
      <HStack gap={2} wrap="wrap" vAlign="center">
        <Status value={item.state} />
        <Text type="supporting">{item.kind}</Text>
        <Text type="supporting">{sourceName}</Text>
      </HStack>
      <Heading level={2} style={{fontSize: '1.1rem', fontFamily: 'var(--font-family-body)'}}>
        {item.title}
      </Heading>
      <Text type="supporting">Recorded {new Date(item.timestamp).toLocaleString()}</Text>
      <HStack gap={2}>
        {[
          ['Execution duration', duration(item.duration_ms)],
          ['Rows returned', query?.result_summary?.row_count ?? '—'],
        ].map(([label, val]) => (
          <VStack key={label} gap={1} style={{...surface, flex: 1, padding: 'var(--spacing-3)'}}>
            <Text type="supporting">{label}</Text>
            <Text weight="medium">{val}</Text>
          </VStack>
        ))}
      </HStack>
      {!query && !error && <Text role="status">Loading details…</Text>}
      {sql && (
        <VStack gap={2}>
          <Text type="supporting">{item.kind === 'SQL Studio' ? 'Manual SQL' : 'Generated SQL'}</Text>
          <CodeBlock
            container="section"
            code={sql}
            language="sql"
            hasLanguageLabel={false}
            isWrapped={false}
            width="100%"
          />
        </VStack>
      )}
      {failure && <Text role="status">{failure}</Text>}
      {query?.validation?.warnings.map((w) => (
        <Text key={w}>{w}</Text>
      ))}
      {query?.result_summary && (
        <VStack gap={2} style={{...surface, padding: 'var(--spacing-3)'}}>
          <Text type="supporting">Stored result summary</Text>
          <Text>{query.result_summary.display_summary}</Text>
        </VStack>
      )}
      {rowMessage && <Text type="supporting">{rowMessage}</Text>}
      {rows && (
        <details>
          <summary>
            Historical results · {rows.returned_count} of {rows.total_row_count} rows
          </summary>
          <VStack gap={2} style={{overflowX: 'auto'}}>
            <table aria-label="Historical results">
              <thead>
                <tr>
                  {rows.columns.map((c, i) => (
                    <th key={i}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.rows.map((r, i) => (
                  <tr key={i}>
                    {r.map((v, j) => (
                      <td key={j}>{String(v ?? 'NULL')}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {query?.presentation ? query.presentation.kind !== 'table' && <InsightPlot full item={{
              record:{chart:query.presentation}, columns:rows.columns,row_count:rows.total_row_count,
              preview:rows.rows.flatMap(row=>{
                const key=row[query.presentation!.category],raw=row[query.presentation!.measure];
                const value=typeof raw==='number'?raw:typeof raw==='string' && /^-?\d+(\.\d+)?$/.test(raw)?Number(raw):NaN;
                return key!=null && Number.isFinite(value)?[[String(key),value] as [string,number]]:[];
              })
            }}/> : <ResultChart page={rows} />}
          </VStack>
        </details>
      )}
      {insight && (
        <VStack
          gap={1}
          style={{...surface, background: 'var(--workspace-card-sage)', padding: 'var(--spacing-3)'}}
        >
          <Text type="supporting">Result observation</Text>
          <Text>{insight}</Text>
        </VStack>
      )}
      {error && (
        <VStack role="alert">
          <Text>{error}</Text>
          {!query && <Button label="Retry details" onClick={() => setRetry((i) => i + 1)} />}
        </VStack>
      )}
      {message && <Text role="status">{message}</Text>}
      <HStack wrap="wrap" gap={2}>
        {query?.session.state==="succeeded"&&<SaveInsight query={query}/>}
        {item.kind === 'AI Analysis' && (
          <Button
            label="Continue analysis"
            variant="primary"
            size="sm"
            isDisabled={busy || !query}
            onClick={() => void open('continue')}
          />
        )}
        <Button
          label="Open in SQL Studio"
          size="sm"
          isDisabled={busy || !sql}
          onClick={() => void open('studio')}
        />
        <Button
          label="Run again"
          size="sm"
          isDisabled={busy || !sql}
          onClick={() => void open('rerun')}
        />
        <Button
          label="Copy SQL"
          size="sm"
          isDisabled={!sql}
          onClick={() =>
            sql &&
            void navigator.clipboard.writeText(sql).then(
              () => setMessage('SQL copied.'),
              () => setError('Clipboard unavailable. Select and copy the SQL.'),
            )
          }
        />
        <Button label="Delete entry" size="sm" isDisabled={busy} onClick={() => ask(true)} />
      </HStack>
      <AlertDialog
        isOpen={confirm}
        onOpenChange={ask}
        title="Delete history entry?"
        description="Remove this entry from workspace history. The execution audit record is retained."
        cancelLabel="Cancel"
        actionLabel="Delete from history"
        onAction={() => void remove()}
      />
    </VStack>
  );
}
