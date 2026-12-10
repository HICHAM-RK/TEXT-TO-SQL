import {useEffect, useState} from 'react';
import {Icon} from '@astryxdesign/core/Icon';
import {
  ArrowUpRight,
  Code2,
  RotateCw,
  Copy,
  Pencil,
  Download,
  Trash2,
  Database,
  Bookmark,
  MessageSquare,
} from 'lucide-react';
import {Button} from '@astryxdesign/core/Button';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {AlertDialog} from '@astryxdesign/core/AlertDialog';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {
  readInsight,
  changeInsight,
  approveReviewedQuery,
  executeReviewedQuery,
  getReviewedQuery,
  insightRows,
  lookupCatalog,
  insightCsv,
  type InsightCard,
  type QueryResultPage,
  ApiError,
  type StudioReview,
} from '../../api';
import {WORKSPACE_ID} from '../../useCsvJourney';
import type {OpenHistorical} from '../history/HistoryDetail';
import {duration} from '../history/historyDisplay';

import {surface} from '../schemaStyles';
import {ManageInsight} from './ManageInsight';
import {InsightPlot} from './InsightChart';
import {previewMetric, resultObservation} from '../chart-data';
type Context = {page: QueryResultPage | null};
async function context(item: InsightCard): Promise<Context> {
  try {
    return {page: await insightRows(item.record)};
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) return {page: null};
    throw e;
  }
}
const panel = {...surface, padding: 'var(--spacing-5)', minWidth: 0};
const date = (v: string) => new Date(v).toLocaleString();
export function InsightDetail({id, onOpen}: {id: string; onOpen: OpenHistorical}) {
  const [item, setItem] = useState<InsightCard | null>(null),
    [ctx, setContext] = useState<Context | null>(null),
    [attempt, retry] = useState(0);
  const [manage, setManage] = useState(''),
    [error, fail] = useState(''),
    [busy, wait] = useState(''),
    [notice, announce] = useState('');
  const [review, setReview] = useState<StudioReview | null>(null);
  const compact = useMediaQuery('(max-width: 899px)');
  useEffect(() => {
    const abort = new AbortController();
    readInsight(WORKSPACE_ID, id, abort.signal)
      .then(async (i) => {
        const c = await context(i);
        if (!abort.signal.aborted) {
          setItem(i);
          setContext(c);
          fail('');
        }
      })
      .catch((e) => {
        if (!abort.signal.aborted) fail(e.message);
      });
    return () => abort.abort();
  }, [id, attempt]);
  async function act(label: string, fn: () => Promise<void>) {
    wait(label);
    fail('');
    announce('');
    try {
      await fn();
    } catch (e) {
      fail(e instanceof Error ? e.message : 'The action failed.');
    } finally {
      wait('');
    }
  }
  const record = item?.record;
  async function open(studio: boolean) {
    if (!record || !ctx) return;
    await act('Opening query…', async () => {
      const original = await getReviewedQuery(record.workspace_id, record.original_session);
      const source = await lookupCatalog(record.workspace_id, record.source_id).catch(() => {
        throw Error('The original source is unavailable or has changed.');
      });
      if (record.origin.catalog_version !== source.catalog.version)
        throw Error('The original catalog version has changed.');
      const same =
        original.session.candidate_revision === record.origin.revision &&
        original.candidate?.fingerprint === record.origin.fingerprint;
      if (!same && !studio)
        throw Error(
          'The original analysis has a newer revision. Open the saved SQL in Studio to continue.',
        );
      const query = same ? original : (await changeInsight(record, 'prepare', {})).query;
      await onOpen(source, query, studio);
    });
  }
  async function prepare() {
    if (!record) return;
    await act('Validating refresh…', async () => {
      const r = await changeInsight(record, 'prepare', {});
      if (r.query.validation?.disposition !== 'passed')
        throw Error('Refresh validation failed. Your saved snapshot is unchanged.');
      setReview(r);
    });
  }
  async function run() {
    if (!review || !record) return;
    const sid = review.query.session.session_id;
    setReview(null);
    await act('Refreshing data…', async () => {
      await approveReviewedQuery(record.workspace_id, sid, crypto.randomUUID());
      const completed = await executeReviewedQuery(record.workspace_id, sid, crypto.randomUUID());
      if (completed.session.state !== 'succeeded')
        throw Error('Refresh failed. Your previous snapshot is available.');
      const next = await changeInsight(record, 'refresh', {session: sid});
      setContext(null);
      setItem(next);
      setContext(await context(next));
      announce('Refresh complete. Showing the new execution.');
    });
  }
  const sql = record?.origin.sql,
    observation = resultObservation(
      ctx?.page ??
        (item && record && item.preview.length
          ? {
              columns: [item.columns[record.chart.category], item.columns[record.chart.measure]],
              rows: item.preview,
              offset: 0,
              total_row_count: item.row_count,
              has_more: item.preview.length < item.row_count,
              returned_count: item.preview.length,
            }
          : null),
      item?.truncated ?? true,
    );
  return (
    <VStack gap={4} style={{padding: compact ? 'var(--spacing-4)' : 'var(--spacing-8)', minWidth: 0}}>
      <HStack gap={2} hAlign="between" wrap="wrap" vAlign="center">
        <Button size="sm" label="← Back to saved insights" href="#insights" />
        {record && (
          <HStack wrap="wrap" gap={2} vAlign="center">
            <Icon icon={Bookmark} size="sm" />
            <Text type="supporting">
              {record.refreshed_at ? 'Refreshed snapshot' : 'Saved snapshot'}
            </Text>
            <HStack
              gap={1}
              vAlign="center"
              style={{
                padding: 'var(--spacing-1) var(--spacing-2)',
                borderRadius: 'var(--radius-full)',
                background: 'var(--workspace-card-blue)',
              }}
            >
              <Icon icon={Database} size="sm" />
              <Text type="supporting">{record.source_name}</Text>
            </HStack>
          </HStack>
        )}
      </HStack>
      {error && (
        <VStack role="alert" gap={1}>
          <Text>{error}</Text>
          <Button label="Reload insight" size="sm" onClick={() => retry((i) => i + 1)} />
        </VStack>
      )}
      {busy && <Text role="status">{busy}</Text>}
      {notice && <Text role="status">{notice}</Text>}
      {!item && !error && <Text role="status">Loading insight…</Text>}
      {item && record && ctx && (
        <>
          <VStack style={panel} gap={3}>
            <Heading
              level={2}
              style={{
                fontFamily: 'var(--font-family-heading)',
                fontSize: '1.6rem',
                overflowWrap: 'anywhere',
              }}
            >
              {record.title}
            </Heading>
            {record.description && <Text>{record.description}</Text>}
            <HStack wrap="wrap" gap={2} vAlign="center">
              {!/^SQL Studio · /.test(record.origin.question) && (
                <HStack
                  gap={1}
                  vAlign="center"
                  style={{...surface, padding: 'var(--spacing-1) var(--spacing-2)'}}
                >
                  <Icon icon={MessageSquare} size="sm" />
                  <Text type="supporting">{record.origin.question}</Text>
                </HStack>
              )}
              <Text type="supporting">
                Saved {date(record.created_at)} ·{' '}
                {record.refreshed_at
                  ? 'Last refreshed ' + date(record.refreshed_at)
                  : 'Original execution'}
              </Text>
            </HStack>
            <HStack wrap="wrap" gap={2}>
              <Button
                label="Continue analysis"
                icon={<Icon icon={ArrowUpRight} size="sm" />}
                style={{borderRadius: 'var(--radius-full)'}}
                variant="primary"
                size="sm"
                isDisabled={!!busy}
                onClick={() => void open(false)}
              />
              <Button
                label="Open in SQL Studio"
                icon={<Icon icon={Code2} size="sm" />}
                style={{borderRadius: 'var(--radius-full)'}}
                size="sm"
                isDisabled={!!busy}
                onClick={() => void open(true)}
              />
              <Button
                label="Refresh data"
                icon={<Icon icon={RotateCw} size="sm" />}
                size="sm"
                isDisabled={!!busy}
                onClick={() => void prepare()}
              />
              <Button
                label="Copy SQL"
                icon={<Icon icon={Copy} size="sm" />}
                size="sm"
                isDisabled={!sql}
                onClick={() =>
                  sql &&
                  void act('Copying…', async () => {
                    await navigator.clipboard.writeText(sql);
                    announce('SQL copied.');
                  })
                }
              />
              <Button
                label="Rename insight"
                icon={<Icon icon={Pencil} size="sm" />}
                size="sm"
                isDisabled={!!busy}
                onClick={() => setManage('edit')}
              />
              {ctx.page && (
                <Button
                  label="Export results"
                  icon={<Icon icon={Download} size="sm" />}
                  size="sm"
                  href={insightCsv(record)}
                />
              )}
              <Button
                label="Delete insight"
                icon={<Icon icon={Trash2} size="sm" />}
                size="sm"
                isDisabled={!!busy}
                onClick={() => setManage('delete')}
              />
            </HStack>
            {manage && (
              <ManageInsight
                inline
                item={item}
                action={manage}
                close={() => setManage('')}
                onChange={setItem}
                onDelete={() => {
                  window.location.hash = 'insights';
                }}
              />
            )}
          </VStack>
          <VStack
            gap={4}
            style={{
              display: 'grid',
              gridTemplateColumns: compact ? 'minmax(0,1fr)' : 'minmax(0,7fr) minmax(0,5fr)',
            }}
          >
            <VStack gap={3} style={{minWidth: 0}}>
              <HStack gap={2} wrap="wrap">
                {[
                  ['Returned rows', item.row_count],
                  ['Execution duration', duration(record.run.duration_ms)],
                  previewMetric(item)
                    ? [
                        'Peak ' + item.columns[record.chart.measure].replaceAll('_', ' '),
                        Math.max(...item.preview.map(([, v]) => v)).toLocaleString(),
                      ]
                    : ['Source tables', record.origin.tables.length],
                ].map(([label, value]) => (
                  <VStack key={label} gap={1} style={{...panel, flex: '1 1 7rem'}}>
                    <Text type="supporting">{label}</Text>
                    <Text weight="medium">{value}</Text>
                  </VStack>
                ))}
              </HStack>
              <VStack style={panel} gap={3}>
                <HStack wrap="wrap" hAlign="between">
                  <Text weight="medium">Visualization</Text>
                  <Text type="supporting">
                    {item.preview.length
                      ? item.columns[record.chart.measure] + ' by ' + item.columns[record.chart.category]
                      : 'Saved result'}
                  </Text>
                </HStack>
                <InsightPlot item={item} full />
                {item.preview.length > 0 && item.row_count > item.preview.length && (
                  <Text type="supporting">
                    Showing {item.preview.length} rows from the saved chart window.
                  </Text>
                )}
              </VStack>
              <VStack gap={2} style={{...panel, background: 'var(--workspace-card-sage)'}}>
                <Text weight="medium">Business interpretation</Text>
                <Text>
                  {observation ??
                    (item.preview.length
                      ? 'The chart shows the recorded values for ' +
                        item.preview.length +
                        ' returned groups.'
                      : 'The execution returned ' + item.row_count + ' rows.')}
                </Text>
              </VStack>
            </VStack>
            <VStack gap={3} style={{minWidth: 0}}>
              <VStack style={panel} gap={2}>
                <Text weight="medium">Original SQL</Text>
                {sql && (
                  <CodeBlock
                    container="section"
                    code={sql}
                    language="sql"
                    width="100%"
                    hasLanguageLabel={false}
                    isWrapped
                  />
                )}
              </VStack>
              <VStack style={panel} gap={2}>
                <Text weight="medium">Results table</Text>
                {ctx.page ? (
                  <VStack
                    tabIndex={0}
                    role="region"
                    aria-label="Saved result preview"
                    style={{overflowX: 'auto'}}
                  >
                    <table
                      aria-label="Saved results"
                      style={{borderCollapse: 'collapse', textAlign: 'left', fontSize: '.85rem'}}
                    >
                      <thead>
                        <tr>
                          {ctx.page.columns.map((c, i) => (
                            <th key={i}>{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {ctx.page.rows.map((r, i) => (
                          <tr key={i}>
                            {r.map((v, j) => (
                              <td
                                key={j}
                                style={{borderTop: 'var(--stitch-border)', padding: 'var(--spacing-2)'}}
                              >
                                {String(v ?? 'NULL')}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <Text type="supporting">
                      Showing {ctx.page.returned_count} of {item.row_count} rows.
                    </Text>
                  </VStack>
                ) : (
                  <Text>Historical rows are unavailable. The saved summary is retained.</Text>
                )}
              </VStack>
              <VStack gap={1} style={panel}>
                <Text weight="medium">Tables referenced</Text>
                <Text type="supporting">{record.origin.tables.join(', ')}</Text>
                <Text type="supporting">Validated SQL · Revision {record.run.revision}</Text>
              </VStack>
            </VStack>
          </VStack>
          {review && (
            <AlertDialog
              isOpen
              onOpenChange={(v) => {
                if (!v) setReview(null);
              }}
              title="Approve insight refresh?"
              description={
                'Run the validated original SQL once on ' +
                record.source_name +
                ' within ' +
                review.timeout_seconds +
                ' seconds and ' +
                review.max_rows +
                ' returned rows. The saved snapshot updates after success.'
              }
              cancelLabel="Cancel"
              actionLabel="Approve refresh once"
              onAction={() => void run()}
            />
          )}
        </>
      )}
    </VStack>
  );
}
