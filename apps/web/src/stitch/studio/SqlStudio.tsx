import {useEffect, useRef, useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Heading, Text} from '@astryxdesign/core/Text';
import {AlertDialog} from '@astryxdesign/core/AlertDialog';
import {Icon} from '@astryxdesign/core/Icon';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {
  PanelLeft,
  PanelRight,
  CodeXml,
  Sparkles,
  ShieldCheck,
  ChartColumn,
  Play,
  Copy,
  Plus,
} from 'lucide-react';
import type {EditorView} from '@codemirror/view';
import {format} from 'sql-formatter';
import {
  approveReviewedQuery,
  executeReviewedQuery,
  getReviewedQuery,
  getReviewedQueryResultPage,
  getReviewedQueryProgress,
  readCatalog,
  studioCommand,
  type CsvSourceResponse,
  type QueryResultPage,
  type StudioReview,
  type ReviewedQueryResponse,
} from '../../api';
import {SqlEditor} from './SqlEditor';
import {StudioAssistant} from './StudioAssistant';
import {StudioResults} from './StudioResults';
import {StudioSchema, ResizeHandle} from './StudioSidebars';
import {surface} from '../schemaStyles';

type Tab = {
  id: string;
  name: string;
  sql: string;
  saved: string | null;
  origin?: string;
  question?: string;
};
type Book = {tabs: Tab[]; active: string};
const books = new WeakMap<CsvSourceResponse, Book>();
function newTab(n: number): Tab {
  return {id: crypto.randomUUID(), name: 'Query ' + n, sql: '', saved: null};
}
function openBook(source: CsvSourceResponse, imported: ReviewedQueryResponse | null): Book {
  const first = newTab(1);
  const existing = books.get(source) ?? {tabs: [first], active: first.id};
  const candidate = imported?.candidate;
  if (
    !candidate ||
    !imported ||
    candidate.source_id !== source.source.source_id ||
    candidate.catalog_version !== source.catalog.version
  )
    return existing;
  const id = imported.session.session_id + '-' + imported.session.candidate_revision;
  if (existing.tabs.some((t) => t.id === id)) return {...existing, active: id};
  const tab = {
    id,
    name: /^SQL Studio · [0-9a-f]{64}$/.test(imported.question)?'Historical SQL':'Analysis SQL',
    sql: candidate.sql,
    saved: null,
    origin: imported.session.session_id,
    question: /^SQL Studio · [0-9a-f]{64}$/.test(imported.question)?'Historical SQL Studio draft':'From AI Analysis · '+imported.question,
  };
  return {tabs: [...existing.tabs, tab], active: id};
}
const traits = [
  ['Write and edit SQL', CodeXml, 'blue'],
  ['Get AI help and suggestions', Sparkles, 'lilac'],
  ['Validate and run queries', ShieldCheck, 'sage'],
  ['Explore results and charts', ChartColumn, 'peach'],
] as const;

export default function SqlStudio({
  source,
  imported,
}: {
  source: CsvSourceResponse | null;
  imported: ReviewedQueryResponse | null;
}) {
  const [verified, setVerified] = useState<CsvSourceResponse | null>(null),
    [error, setError] = useState(''),
    [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!source || source.source.status !== 'active') return;
    const controller = new AbortController();
    setError('');
    setVerified(null);
    readCatalog(source, controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        if (
          result.source.source_id !== source.source.source_id ||
          result.catalog.version !== source.catalog.version
        )
          throw Error('Catalog changed. Review your source.');
        setVerified(result);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [source, retry]);
  if (source && verified) return <StudioBody source={verified} owner={source} imported={imported} />;
  return (
    <VStack role="main" gap={4} style={{padding: 'var(--spacing-8)'}}>
      <Heading level={1}>SQL Studio</Heading>
      <Text role="status">
        {error ||
          (source?.source.status === 'active'
            ? 'Loading approved schema…'
            : 'Connect and approve a CSV collection to open SQL Studio.')}
      </Text>
      {error && <Button label="Retry schema" onClick={() => setRetry((x) => x + 1)} />}
      <Button label="Manage data sources" href="#sources" />
    </VStack>
  );
}
function StudioBody({
  source,
  owner,
  imported,
}: {
  source: CsvSourceResponse;
  owner: CsvSourceResponse;
  imported: ReviewedQueryResponse | null;
}) {
  const [book, setBook] = useState(() => openBook(owner, imported));
  useEffect(() => {
    books.set(owner, book);
  }, [owner, book]);
  const tab = book.tabs.find((t) => t.id === book.active)!;
  const compact = useMediaQuery('(max-width: 1099px)');
  const [schema, showSchema] = useState(!compact),
    [ai, showAi] = useState(!compact);
  const [left, setLeft] = useState<number | null>(null),
    [right, setRight] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [runs] = useState(() => new Map<string, TabRun>());
  const host = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1200);
  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const obs = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  useEffect(() => {
    showSchema(!compact);
    showAi(!compact);
  }, [compact]);
  const clamp = (n: number) => Math.max(160, Math.min(410, width * 0.35, n));
  const schemaWidth = clamp(left ?? width * 0.25 - 5),
    aiWidth = clamp(right ?? width * 0.25 - 5);
  const view = useRef<EditorView | null>(null);
  function patch(changes: Partial<Tab>) {
    setBook((old) => ({...old, tabs: old.tabs.map((t) => (t.id === tab.id ? {...t, ...changes} : t))}));
  }
  function replace(sql: string, insert = false) {
    const ed = view.current;
    if (!ed || busy) return;
    ed.dispatch({
      changes: insert
        ? ed.state.replaceSelection(sql).changes
        : {from: 0, to: ed.state.doc.length, insert: sql},
    });
    ed.focus();
  }
  const tabs = (
    <HStack gap={1} wrap="wrap" vAlign="center">
      {book.tabs.map((t) => (
        <Button
          key={t.id}
          label={t.name + (t.saved !== t.sql && !!t.sql ? ' •' : '')}
          aria-pressed={t.id === tab.id}
          size="sm"
          isDisabled={busy}
          variant={t.id === tab.id ? 'secondary' : 'ghost'}
          onClick={() => setBook({...book, active: t.id})}
        />
      ))}
      <Button
        label="New query tab"
        isIconOnly
        size="sm"
        isDisabled={busy}
        variant="ghost"
        icon={<Icon icon={Plus} size="sm" />}
        onClick={() => {
          const t = newTab(book.tabs.length + 1);
          setBook({tabs: [...book.tabs, t], active: t.id});
        }}
      />
    </HStack>
  );
  return (
    <VStack role="main" gap={0} style={{flex: 1, minWidth: 0}}>
      <VStack
        gap={3}
        style={{padding: 'var(--spacing-3) var(--spacing-8)', borderBottom: 'var(--stitch-border)'}}
      >
        <HStack gap={2} wrap="wrap" hAlign="between" vAlign="end">
          <VStack gap={1}>
            <Heading
              level={1}
              style={{
                lineHeight: 1.15,
                fontFamily: 'var(--font-family-heading)',
                fontSize: 'var(--schema-title)',
                fontWeight: 400,
                margin: 0,
              }}
            >
              SQL Studio
            </Heading>
            <Text type="supporting" style={{fontSize: '0.95rem'}}>
              Write, refine and execute SQL queries with AI assistance and full control over your data.
            </Text>
          </VStack>
          <HStack gap={2}>
            <Button
              size="sm"
              label="Schema"
              icon={<Icon icon={PanelLeft} size="sm" />}
              aria-expanded={schema}
              onClick={() => showSchema(!schema)}
            />
            <Button
              size="sm"
              label="AI Assistant"
              icon={<Icon icon={PanelRight} size="sm" />}
              aria-expanded={ai}
              onClick={() => showAi(!ai)}
            />
          </HStack>
        </HStack>
        {!compact && (
          <HStack gap={2}>
            {traits.map(([label, icon, color]) => (
              <HStack
                key={label}
                gap={2}
                vAlign="center"
                style={{
                  ...surface,
                  flex: 1,
                  background:
                    color === 'lilac' ? 'var(--studio-lilac)' : `var(--workspace-card-${color})`,
                  padding: 'var(--spacing-2)',
                }}
              >
                <Icon icon={icon} size="sm" />
                <Text type="supporting">{label}</Text>
              </HStack>
            ))}
          </HStack>
        )}
      </VStack>
      <HStack
        ref={host}
        gap={0}
        style={{flex: 1, minWidth: 0, flexDirection: compact ? 'column' : 'row'}}
      >
        {schema && (
          <>
            <VStack style={{width: compact ? '100%' : schemaWidth, flexShrink: 0}}>
              <StudioSchema source={source} locked={busy} insert={(v) => replace(v, true)} />
            </VStack>
            {!compact && (
              <ResizeHandle side="schema" width={schemaWidth} resize={(v) => setLeft(clamp(v))} />
            )}
          </>
        )}
        <VStack gap={4} style={{padding: 'var(--spacing-4)', flex: 1, minWidth: 0}}>
          <WorkTab
            key={tab.id}
            source={source}
            tab={tab}
            tabs={tabs}
            view={view}
            busy={busy}
            setBusy={setBusy}
            patch={patch}
            runs={runs}
            replace={replace}
          />
        </VStack>
        {ai && (
          <>
            {!compact && (
              <ResizeHandle side="assistant" width={aiWidth} resize={(v) => setRight(clamp(v))} />
            )}
            <VStack
              style={{
                width: compact ? '100%' : aiWidth,
                flexShrink: 0,
                background: 'var(--color-background-surface)',
              }}
            >
              <StudioAssistant
                key={tab.id}
                source={source}
                sql={tab.sql}
                locked={busy}
                apply={(v) => replace(v)}
              />
            </VStack>
          </>
        )}
      </HStack>
    </VStack>
  );
}

type TabRun = {
  sql: string;
  review: StudioReview | null;
  result: QueryResultPage | null;
  elapsed: number | null;
  keys: {approve: string; execute: string};
};
function WorkTab({
  source,
  tab,
  tabs,
  view,
  busy,
  setBusy,
  patch,
  replace,
  runs,
}: {
  runs: Map<string, TabRun>;
  source: CsvSourceResponse;
  tab: Tab;
  tabs: React.ReactNode;
  view: React.RefObject<EditorView | null>;
  busy: boolean;
  setBusy: (v: boolean) => void;
  patch: (v: Partial<Tab>) => void;
  replace: (sql: string) => void;
}) {
  const prior = runs.get(tab.id);
  const same = prior?.sql === tab.sql ? prior : undefined;
  const [review, setReview] = useState<StudioReview | null>(same?.review ?? null),
    [result, setResult] = useState<QueryResultPage | null>(same?.result ?? null);
  const [error, setError] = useState(''),
    [notice, setNotice] = useState(''),
    [elapsed, setElapsed] = useState<number | null>(same?.elapsed ?? null),
    [confirm, ask] = useState(false);
  const keys = useRef(same?.keys ?? {approve: '', execute: ''});
  const draft = useRef(tab.sql);
  useEffect(() => {
    runs.set(tab.id, {sql: tab.sql, review, result, elapsed, keys: keys.current});
  }, [tab.id, tab.sql, review, result, elapsed, runs]);
  const workspace = source.source.workspace_id;
  const clear = () => {
    setReview(null);
    setResult(null);
    setElapsed(null);
    setError('');
    setNotice('');
    ask(false);
  };
  function edit(sql: string) {
    draft.current = sql;
    patch({sql});
    clear();
  }
  async function validate(run = false) {
    clear();
    setBusy(true);
    setNotice('Validating SQL…');
    const current = draft.current;
    try {
      const r = await studioCommand(source, 'validate', current);
      if (draft.current !== current) return;
      setReview(r);
      setNotice('');
      if (r.query.validation?.disposition !== 'passed') {
        setError(
          'Validation rejected · ' +
            (r.query.validation?.warnings.join(' ') || r.query.validation?.checks.join(', ')),
        );
        return;
      }
      keys.current = {approve: crypto.randomUUID(), execute: crypto.randomUUID()};
      if (run) ask(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Validation failed.');
      setNotice('');
    } finally {
      setBusy(false);
    }
  }
  async function load(id: string) {
    const first = await getReviewedQueryResultPage(workspace, id, 0, 200);
    const rows = [...first.rows];
    while (rows.length < first.total_row_count) {
      const next = await getReviewedQueryResultPage(workspace, id, rows.length, 200);
      if (!next.rows.length) throw Error('Result page unavailable.');
      rows.push(...next.rows);
    }
    setResult({...first, rows, returned_count: rows.length, has_more: false});
  }
  async function run() {
    if (
      !review ||
      draft.current !== review.query.candidate?.sql ||
      review.query.validation?.disposition !== 'passed'
    )
      return;
    const id = review.query.session.session_id;
    ask(false);
    setBusy(true);
    setError('');
    setNotice('Executing approved query…');
    try {
      await approveReviewedQuery(workspace, id, keys.current.approve);
      const completed = await executeReviewedQuery(workspace, id, keys.current.execute);
      setReview({...review, query: completed});
      if (completed.session.state !== 'succeeded')
        throw Error('Execution failed. Review your SQL and source.');
      await load(id);
      const events = await getReviewedQueryProgress(workspace, id);
      const start = events.find((e) => e.stage === 'execute' && e.status === 'started');
      const end = events.find((e) => e.stage === 'execute' && e.status === 'completed');
      if (start && end)
        setElapsed(Math.max(0, Date.parse(end.occurredAt) - Date.parse(start.occurredAt)));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Execution failed.');
      try {
        const latest = await getReviewedQuery(workspace, id);
        setReview({...review, query: latest});
        if (latest.session.state === 'failed')
          setError('Execution failed safely. Check the source and validate again.');
      } catch {
        setError('Could not confirm the outcome. Reconnect and check the same request.');
      }
    } finally {
      setNotice('');
      setBusy(false);
    }
  }
  const valid =
    review?.query.validation?.disposition === 'passed' &&
    review.query.session.state === 'awaiting_approval';
  return (
    <>
      <VStack gap={0} style={{...surface, minWidth: 0}}>
        <VStack
          gap={1}
          style={{padding: 'var(--spacing-1) var(--spacing-3)', borderBottom: 'var(--stitch-border)'}}
        >
          {tabs}
          <HStack gap={1} wrap="wrap" vAlign="center">
            <Text type="supporting">
              {valid
                ? 'Valid SQL'
                : review?.query.session.state === 'succeeded'
                  ? 'Executed'
                  : tab.sql
                    ? 'Edited SQL'
                    : 'Draft'}
            </Text>
            <Button
              label="Validate"
              size="sm"
              isDisabled={busy || !tab.sql.trim()}
              onClick={() => void validate()}
            />
            <Button
              label="Format"
              size="sm"
              isDisabled={busy || !tab.sql.trim()}
              onClick={() => {
                try {
                  replace(format(tab.sql, {language: 'sql', keywordCase: 'upper'}));
                } catch {
                  setError('Could not format this SQL. Check its syntax.');
                }
              }}
            />
            <Button
              label="Save"
              size="sm"
              isDisabled={busy || !tab.sql.trim()}
              onClick={() => {
                patch({saved: tab.sql});
                setNotice('Saved to this workspace session.');
              }}
            />
            {tab.saved !== null && tab.saved !== tab.sql && (
              <Button
                size="sm"
                label="Restore saved SQL"
                isDisabled={busy}
                onClick={() => replace(tab.saved!)}
              />
            )}
            <Button
              label="Copy SQL"
              size="sm"
              isIconOnly
              variant="ghost"
              icon={<Icon icon={Copy} size="sm" />}
              isDisabled={!tab.sql}
              onClick={() => {
                navigator.clipboard.writeText(tab.sql).then(
                  () => setNotice('Copied SQL.'),
                  () => setError('Clipboard unavailable. Select and copy the SQL.'),
                );
              }}
            />
            <Button
              label="Run query"
              size="sm"
              variant="primary"
              icon={<Icon icon={Play} size="sm" />}
              style={{borderRadius: 'var(--radius-full)'}}
              isDisabled={busy || !tab.sql.trim()}
              onClick={() => (valid ? ask(true) : void validate(true))}
            />
          </HStack>
        </VStack>
        <SqlEditor initial={tab.sql} view={view} source={source} onChange={edit} locked={busy} />
        <HStack
          gap={2}
          hAlign="between"
          wrap="wrap"
          style={{borderTop: 'var(--stitch-border)', padding: 'var(--spacing-1) var(--spacing-3)'}}
        >
          <Text type="supporting">Autocomplete · Ctrl + Space</Text>
          <Text type="supporting">DuckDB · Read-only</Text>
        </HStack>
      </VStack>
      {tab.question && <Text type="supporting">{tab.question}</Text>}
      {notice && <Text role="status">{notice}</Text>}
      {error && <Text role="alert">{error}</Text>}
      <StudioResults
        key={review?.query.session.session_id ?? 'draft'}
        data={result}
        review={review}
        elapsed={elapsed}
        error={error}
        onRetry={() => {
          if (review) {
            setBusy(true);
            void load(review.query.session.session_id)
              .catch(() => setError('Result rows are unavailable.'))
              .finally(() => setBusy(false));
          }
        }}
      />
      <AlertDialog
        isOpen={confirm}
        onOpenChange={ask}
        title="Approve this query?"
        description={`Run the validated SQL once on ${source.files.map((f) => f.original_name).join(', ')} within ${review?.timeout_seconds} seconds and ${review?.max_rows} returned rows.`}
        cancelLabel="Cancel"
        actionLabel="Approve and run once"
        onAction={run}
      />
    </>
  );
}
