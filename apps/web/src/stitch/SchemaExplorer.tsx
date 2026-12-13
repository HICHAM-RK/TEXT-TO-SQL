import {RelationshipEditor, RelationshipFacts} from './RelationshipEditor';
import {useEffect, useMemo, useRef, useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {Text, Heading} from '@astryxdesign/core/Text';
import {TextInput} from '@astryxdesign/core/TextInput';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {
  ChevronDown,
  ChevronRight,
  Copy,
  Network,
  RefreshCw,
  Search,
  Sparkles,
  Table2,
  X,
} from 'lucide-react';
import {ApiError, readCatalog, readColumnProfile, type ColumnProfile, type CsvSourceResponse} from '../api';
import {TablePreview} from './TablePreview';
import {mono, surface} from './schemaStyles';
import {SchemaMap, type Relation} from './SchemaMap';
import {observedCardinality, type Link} from './relationshipDetails';

type Props = {onReview:(source:CsvSourceResponse)=>void; source: CsvSourceResponse | null; onAsk: (name: string) => void};

function RelationshipInspector({link, close}: {link: Link; close: () => void}) {
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => closeButton.current?.focus(), []);
  return (
    <VStack role="complementary" aria-label="Relationship details" gap={4}
      onKeyDown={(event) => {
        if (event.key === 'Escape') {
          event.stopPropagation();
          close();
        }
      }}
      style={{height: '100%', overflowY: 'auto', background: 'var(--color-background-surface)',
        borderLeft: 'var(--stitch-border)', padding: 'var(--spacing-4)'}}>
      <HStack gap={2} hAlign="between" vAlign="center"
        style={{borderBottom: 'var(--stitch-border)', paddingBottom: 'var(--spacing-3)'}}>
        <Heading level={2}>Relationship details</Heading>
        <Button ref={closeButton} variant="ghost" size="sm" label="Close relationship details"
          isIconOnly icon={<Icon icon={X} size="sm" />} onClick={close} />
      </HStack>
      <Text type="label">{link.manual ? 'Approved manual mapping' : 'Approved inferred mapping'}</Text>
      <RelationshipFacts link={link} />
      <Text type="supporting">
        Counts come from up to 50,000 rows per table and exclude null keys.
      </Text>
    </VStack>
  );
}

function Inspector({
  table,
  source,
  links,
  inspect,
  onAsk,
}: {
  table: Relation;
  source: CsvSourceResponse;
  links: Link[];
  inspect: (name: string) => void;
  onAsk: Props['onAsk'];
}) {
  const [notice, setNotice] = useState('');
  const file = source.files.find(item => item.relation_name === table.name);
  const [fieldName, setFieldName] = useState('');
  const [profile, setProfile] = useState<ColumnProfile | null>(null);
  const [profileError, setProfileError] = useState(false);
  useEffect(() => {
    if (!fieldName || !file) return;
    const controller = new AbortController();
    readColumnProfile(source, file.table_id, fieldName, controller.signal)
      .then(data => {if (!controller.signal.aborted) setProfile(data);})
      .catch(() => {if (!controller.signal.aborted) setProfileError(true);});
    return () => controller.abort();
  }, [source, file, fieldName]);
  const related = links.filter((l) => l.left_relation === table.name || l.right_relation === table.name);
  const copy = (name: string) => (
    <Button
      variant="ghost"
      size="sm"
      isIconOnly
      label={`Copy ${name}`}
      icon={<Icon icon={Copy} size="sm" />}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(name);
          setNotice(`Copied ${name}`);
        } catch {
          setNotice('Clipboard unavailable. Select and copy the name manually.');
        }
      }}
    />
  );
  return (
    <VStack
      role="complementary"
      aria-label="Table details"
      gap={4}
      style={{
        height: '100%',
        background: 'var(--color-background-surface)',
        borderLeft: 'var(--stitch-border)',
        padding: 'var(--spacing-4)',
      }}
    >
      <HStack
        gap={1}
        vAlign="center"
        style={{borderBottom: 'var(--stitch-border)', paddingBottom: 'var(--spacing-3)'}}
      >
        <VStack gap={0} style={{flex: 1, minWidth: 0}}>
          <Text weight="medium" style={{...mono, fontSize: '1rem'}}>
            {table.name}
          </Text>
          <Text type="supporting">{table.fields.length} columns · CSV{file?.row_count != null && ` · ${file.row_count.toLocaleString()} rows`}</Text>
        </VStack>
        {copy(table.name)}
        <Button
          variant="ghost"
          size="sm"
          label="Close details"
          isIconOnly
          icon={<Icon icon={X} size="sm" />}
          onClick={() => inspect('')}
        />
      </HStack>
      <VStack gap={3} style={{overflow: 'auto', flex: 1, overflowWrap: 'anywhere'}}>
        {notice && (
          <Text role="status" type="supporting">
            {notice}
          </Text>
        )}
        <Text type="label">Columns &amp; keys</Text>
        <VStack
          gap={0}
          style={{
            ...surface,
            background: 'var(--color-background-body)',
            paddingInline: 'var(--spacing-2)',
          }}
        >
          {table.fields.map((field, i) => (
            <HStack
              key={field.name}
              gap={1}
              vAlign="center"
              style={{
                borderTop: i ? 'var(--stitch-border)' : undefined,
                paddingBlock: 'var(--spacing-1)',
              }}
            >
              <Text style={{...mono, flex: 1}}>{field.name}</Text>
              <VStack gap={0}>
                <Text type="supporting" style={mono}>
                  {field.data_type.toLowerCase()}
                </Text>
                <Text type="supporting">{field.is_nullable ? 'Nullable' : 'Not null'}</Text>
              </VStack>
              {copy(field.name)}
            </HStack>
          ))}
        </VStack>
        <Text type="supporting">
          Types inferred by DuckDB. CSV files have no declared keys. Relationship cardinality is observed from up to 50,000 rows per table.
        </Text>
        {file && <VStack gap={2}>
          <label htmlFor="profile-field">Column statistics</label>
          <select id="profile-field" value={fieldName} onChange={event => {
            setProfile(null); setProfileError(false); setFieldName(event.target.value);
          }}>
            <option value="">Choose a column</option>
            {table.fields.map(field => <option key={field.name}>{field.name}</option>)}
          </select>
          {fieldName && <Text role="status" type="supporting">
            {profile ? `${profile.null_count} null · ${profile.distinct_non_null} distinct non-null · ${profile.rows_examined} rows examined`
              : profileError ? 'Column counts unavailable.' : 'Computing column counts…'}
          </Text>}
        </VStack>}
        <Text type="label">Related tables</Text>
        {!related.length && <Text type="supporting">No approved relationships.</Text>}
        {related.map((l) => {
          const left = l.left_relation === table.name;
          const name = left ? l.right_relation : l.left_relation;
          const cardinality = observedCardinality(l, !left);
          return (
            <VStack key={l.proposal_id} gap={1}>
              <HStack>
                <Button label={name} size="sm" variant="secondary" onClick={() => inspect(name)} />
              </HStack>
              <Text type="supporting">
                {l.manual ? "Approved manual mapping" : "Approved inference"} · {left ? l.left_field : l.right_field} ↔{' '}
                {left ? l.right_field : l.left_field}
              </Text>
              <Text type="supporting">
                {cardinality ? `Observed from this table: ${cardinality}` : 'Cardinality unknown'}
              </Text>
            </VStack>
          );
        })}
        <TablePreview source={source} name={table.name} />
        <Text type="supporting">
          {source.files.find((f) => f.relation_name === table.name)?.original_name} · Catalog{' '}
          {source.catalog.version}
        </Text>
      </VStack>
      <VStack style={{borderTop: 'var(--stitch-border)', paddingTop: 'var(--spacing-2)'}}>
        <Button
          variant="primary"
          label="Ask a question about this table"
          icon={<Icon icon={Sparkles} size="sm" />}
          style={{borderRadius: 'var(--radius-full)'}}
          onClick={() => onAsk(table.name)}
        />
      </VStack>
    </VStack>
  );
}

function TableTree({tables, inspect}: {tables: Relation[]; inspect: (name: string) => void}) {
  const [open, setOpen] = useState(true);
  const [expanded, setExpanded] = useState(new Set<string>());
  return (
    <VStack gap={2} style={{height: '100%', overflow: 'auto', padding: 'var(--spacing-4)'}}>
      <Button
        label="CSV collection"
        variant="ghost"
        aria-expanded={open}
        icon={<Icon icon={open ? ChevronDown : ChevronRight} size="sm" />}
        style={{justifyContent: 'flex-start'}}
        onClick={() => setOpen(!open)}
      />
      {open &&
        tables.map((t) => (
          <VStack key={t.name} gap={1} style={{paddingLeft: 'var(--spacing-3)'}}>
            <HStack gap={1} vAlign="center">
              <Button
                label={expanded.has(t.name) ? `Collapse ${t.name}` : `Expand ${t.name}`}
                isIconOnly
                variant="ghost"
                icon={<Icon icon={expanded.has(t.name) ? ChevronDown : ChevronRight} size="sm" />}
                onClick={() => {
                  const next = new Set(expanded);
                  if (next.has(t.name)) next.delete(t.name);
                  else next.add(t.name);
                  setExpanded(next);
                }}
              />
              <Button
                label={t.name}
                icon={<Icon icon={Table2} size="sm" />}
                variant="ghost"
                onClick={() => inspect(t.name)}
              />
            </HStack>
            {expanded.has(t.name) &&
              t.fields.map((f) => (
                <HStack
                  key={f.name}
                  gap={3}
                  wrap="wrap"
                  style={{padding: 'var(--spacing-2)', borderBottom: 'var(--stitch-border)'}}
                >
                  <Text style={{...mono, flex: 1}}>{f.name}</Text>
                  <Text style={mono}>{f.data_type}</Text>
                  <Text type="supporting">{f.is_nullable ? 'Nullable' : 'Not null'}</Text>
                </HStack>
              ))}
          </VStack>
        ))}
    </VStack>
  );
}

export function SchemaExplorer({source, onAsk, onReview}: Props) {
  const compact = useMediaQuery('(max-width: 1050px)');
  const [catalog, setCatalog] = useState<CsvSourceResponse | null>(null);
  const [failure, setFailure] = useState('');
  const [reload, setReload] = useState(0);
  const [filter, setFilter] = useState('');
  const [map, setMap] = useState(true);
  const [selection, select] = useState<string>();
  const [linkSelection, setLinkSelection] = useState<string>();
  const edgeTrigger = useRef<SVGElement | null>(null);
  const active = source?.source.status === 'active';
  useEffect(() => {
    if (!active || !source) return;
    const controller = new AbortController();
    readCatalog(source, controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        if (
          data.source.source_id !== source.source.source_id ||
          data.source.workspace_id !== source.source.workspace_id ||
          data.source.status !== 'active' ||
          data.catalog.version !== source.catalog.version
        ) {
          setFailure('The catalog changed. Review the source again.');
        } else setCatalog(data);
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setFailure(
            error instanceof ApiError && [404, 409].includes(error.status)
              ? 'The source is unavailable or its schema changed. Review your data source.'
              : 'Could not load schema. Check your connection.',
          );
      });
    return () => controller.abort();
  }, [source, active, reload]);
  const search = filter.trim().toLowerCase();
  const tables = useMemo(
    () =>
      catalog?.catalog.relations.filter((t) =>
        [t.name, ...t.fields.map((f) => f.name)].some((value) => value.toLowerCase().includes(search)),
      ) ?? [],
    [catalog, search],
  );
  const links = useMemo(
    () =>
      catalog?.relationship_proposals.filter((l) =>
        catalog.catalog.relationship_ids.includes(l.proposal_id),
      ) ?? [],
    [catalog],
  );
  const visible = useMemo(
    () =>
      links.filter((l) =>
        [l.left_relation, l.right_relation].every((name) => tables.some((t) => t.name === name)),
      ),
    [tables, links],
  );
  const selected =
    selection === undefined && !compact ? tables[0] : tables.find((t) => t.name === selection);
  const selectedLink = map ? visible.find((link) => link.proposal_id === linkSelection) : undefined;
  const closeLink = () => {
    setLinkSelection(undefined);
    requestAnimationFrame(() => edgeTrigger.current?.focus());
  };
  const loading = active && !failure && !catalog;
  const refresh = () => {
    setLinkSelection(undefined);
    setFailure('');
    setCatalog(null);
    setReload((r) => r + 1);
  };
  const inspect = (name: string) => {
    setLinkSelection(undefined);
    if (name && !tables.some((t) => t.name === name)) setFilter('');
    select(name);
  };
  function statusMessage() {
    if (!active) return 'Connect and approve a data source to explore its schema.';
    if (failure) return failure;
    if (loading) return reload ? 'Refreshing schema…' : 'Loading schema…';
    if (!catalog?.catalog.relations.length) return 'This catalog has no tables.';
    return tables.length ? '' : 'No matching tables or columns.';
  }
  const message = statusMessage();
  return (
    <VStack role="main" gap={0} style={{flex: 1, minWidth: 0}}>
      <HStack
        hAlign="between"
        vAlign="center"
        wrap="wrap"
        gap={3}
        style={{
          padding: compact ? 'var(--spacing-4)' : 'var(--spacing-3) var(--spacing-8)',
          borderBottom: 'var(--stitch-border)',
          minHeight: '6.25rem',
          flexShrink: 0,
        }}
      >
        <VStack gap={1}>
          <Heading
            level={1}
            style={{
              fontFamily: 'var(--font-family-heading)',
              fontSize: 'var(--schema-title)',
              fontWeight: 400,
              lineHeight: 1.1,
              margin: 0,
            }}
          >
            Schema explorer
          </Heading>
          <Text type="supporting" style={{fontSize: '0.94rem'}}>
            Understand how your data is connected.
          </Text>
        </VStack>
        <HStack gap={2} wrap="wrap" vAlign="center">
          {active && catalog && <RelationshipEditor source={catalog} onReview={onReview}/>}
          <TextInput
            label="Search tables or columns"
            isLabelHidden
            startIcon={Search}
            hasClear
            placeholder="Search tables or columns…"
            value={filter}
            onChange={(value) => {
              setFilter(value);
              select(undefined);
              setLinkSelection(undefined);
            }}
          />
          <Button
            label="Refresh schema"
            isIconOnly={compact}
            variant="secondary"
            isDisabled={!active || loading}
            onClick={refresh}
            icon={<Icon icon={RefreshCw} size="sm" />}
          />
          <HStack
            gap={0}
            style={{
              ...surface,
              background: 'var(--color-background-muted)',
              padding: 'var(--spacing-1)',
            }}
          >
            <Button
              label="Schema map"
              size="sm"
              variant={map ? 'secondary' : 'ghost'}
              aria-pressed={map}
              icon={<Icon icon={Network} size="sm" />}
              onClick={() => setMap(true)}
            />
            <Button
              label="Table view"
              size="sm"
              variant={map ? 'ghost' : 'secondary'}
              aria-pressed={!map}
              icon={<Icon icon={Table2} size="sm" />}
              onClick={() => {
                setMap(false);
                setLinkSelection(undefined);
              }}
            />
          </HStack>
        </HStack>
      </HStack>
      {message ? (
        <VStack gap={4} hAlign="center" vAlign="center" style={{flex: 1, padding: 'var(--spacing-6)'}}>
          <Text role="status">{message}</Text>
          {failure && <Button label="Retry" onClick={refresh} />}
          {(!active || failure) && <Button label="Manage data sources" href="#sources" />}
          {search && !tables.length && <Button label="Clear search" onClick={() => setFilter('')} />}
        </VStack>
      ) : (
        <HStack
          gap={0}
          style={{
            flex: 1,
            minHeight: 'var(--schema-height)',
            position: 'relative',
          }}
        >
          <VStack style={{flex: 1, minWidth: 0, height: '100%', visibility: compact && (selectedLink || selected) ? 'hidden' : 'visible'}}>
            {map ? (
              <SchemaMap
                key={search}
                tables={tables}
                links={visible}
                selected={selectedLink ? undefined : selected?.name}
                inspect={inspect}
                selectedLink={selectedLink?.proposal_id}
                inspectLink={(id, trigger) => {
                  edgeTrigger.current = trigger;
                  setLinkSelection(id);
                }}
                search={search}
              />
            ) : (
              <TableTree tables={tables} inspect={inspect} />
            )}
          </VStack>
          {(selectedLink || selected) && catalog && (
            <VStack
              style={{
                width: compact ? '100%' : 'var(--schema-inspector)',
                flexShrink: 0,
                position: compact ? 'absolute' : 'relative',
                inset: compact ? 0 : undefined,
                zIndex: compact ? 6 : undefined,
              }}
            >
              {selectedLink ? <RelationshipInspector key={selectedLink.proposal_id} link={selectedLink} close={closeLink} />
                : selected && <Inspector
                key={JSON.stringify([catalog.source.source_id,catalog.catalog.version,selected.name])}
                table={selected}
                source={catalog}
                links={links}
                inspect={inspect}
                onAsk={onAsk}
              />}
            </VStack>
          )}
        </HStack>
      )}
    </VStack>
  );
}
