import {defaultListView} from '../libraryPreference';
import {useEffect, useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {Heading, Text} from '@astryxdesign/core/Text';
import {TextInput} from '@astryxdesign/core/TextInput';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {BookMarked, Grid2X2, List, Search, Plus, X, Ellipsis} from 'lucide-react';
import {listInsights, type InsightCard, type InsightLibrary} from '../../api';
import {WORKSPACE_ID} from '../../useCsvJourney';
import type {OpenHistorical} from '../history/HistoryDetail';
import {surface} from '../schemaStyles';
import {InsightPlot} from './InsightChart';
import {previewMetric} from '../chart-data';
import {ManageInsight} from './ManageInsight';
import {InsightDetail} from './InsightDetail';

const stamp = (s: string) =>
  new Date(s).toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'});
const choice = {
  ...surface,
  padding: 'var(--spacing-2)',
  font: 'inherit',
  fontSize: '.875rem',
  maxWidth: '100%',
};
export default function Insights({
  id,
  onNew,
  onOpen,
}: {
  id?: string;
  onNew: () => void;
  onOpen: OpenHistorical;
}) {
  const [intro, show] = useState(true);
  return (
    <VStack role="main" gap={0} style={{minWidth: 0, flex: 1}}>
      <VStack
        gap={4}
        style={{padding: 'var(--spacing-5) var(--spacing-8)', borderBottom: 'var(--stitch-border)'}}
      >
        <HStack wrap="wrap" vAlign="end" hAlign="between" gap={2}>
          <VStack gap={1}>
            <Heading
              level={1}
              style={{
                fontFamily: 'var(--font-family-heading)',
                fontSize: 'var(--schema-title)',
                fontWeight: 400,
              }}
            >
              Saved insights
            </Heading>
            <Text type="supporting">Your most valuable findings, ready to revisit and explore.</Text>
          </VStack>
          <Button
            label="New analysis"
            icon={<Icon icon={Plus} size="sm" />}
            variant="primary"
            onClick={onNew}
            style={{borderRadius: 'var(--radius-full)'}}
          />
        </HStack>
        {intro && (
          <HStack
            gap={3}
            vAlign="center"
            style={{...surface, padding: 'var(--spacing-3)', background: 'var(--workspace-card-blue)'}}
          >
            <Icon icon={BookMarked} size="sm" />
            <Text>
              Save key answers, SQL queries, and charts from your analyses to build your personal
              analytics library.
            </Text>
            <Button
              label="Dismiss introduction"
              size="sm"
              isIconOnly
              variant="ghost"
              style={{marginLeft: 'auto'}}
              icon={<Icon icon={X} size="sm" />}
              onClick={() => show(false)}
            />
          </HStack>
        )}
      </VStack>
      {id ? <InsightDetail key={id} id={id} onOpen={onOpen} /> : <Library onNew={onNew} />}
    </VStack>
  );
}
function Library({onNew}: {onNew: () => void}) {
  const [search, searchFor] = useState(''),
    [source, chooseSource] = useState(''),
    [sort, chooseSort] = useState('saved'),
    [list, setList] = useState(defaultListView);
  const [data, setData] = useState<InsightLibrary | null>(null),
    [error, fail] = useState(''),
    [reload, retry] = useState(0),
    [cursor, setCursor] = useState(''),
    [done, resolve] = useState('');
  const key = JSON.stringify([search, source, sort, reload, cursor]);
  const [manage, setManage] = useState<{item: InsightCard; action: string} | null>(null),
    [menu, setMenu] = useState('');
  const compact = useMediaQuery('(max-width: 767px)'),
    two = useMediaQuery('(max-width: 1199px)');
  useEffect(() => {
    const abort = new AbortController();
    const timer = setTimeout(
      () => {
        listInsights(WORKSPACE_ID, new URLSearchParams({search, source, sort, cursor}), abort.signal)
          .then((result) => {
            if (abort.signal.aborted) return;
            setData(result);
            fail('');
            resolve(key);
          })
          .catch((e) => {
            if (!abort.signal.aborted) {
              fail(e.message);
              resolve(key);
            }
          });
      },
      search ? 180 : 0,
    );
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [search, source, sort, cursor, key]);
  const refresh = () => {
    setCursor('');
    setMenu('');
    setManage(null);
    retry((n) => n + 1);
  };
  return (
    <VStack gap={5} style={{padding: compact ? 'var(--spacing-4)' : 'var(--spacing-8)', minWidth: 0}}>
      {(!data || data.total > 0) && (
        <HStack wrap="wrap" vAlign="center" gap={2}>
          <TextInput
            width={compact ? '100%' : 'min(40%,28rem)'}
            label="Search saved insights"
            isLabelHidden
            placeholder="Search saved insights…"
            startIcon={Search}
            value={search}
            onChange={(v) => {
              setCursor('');
              searchFor(v);
            }}
          />
          <select
            style={choice}
            aria-label="Filter by source"
            value={source}
            onChange={(e) => {
              setCursor('');
              chooseSource(e.target.value);
            }}
          >
            <option value="">All sources</option>
            {Object.entries(data?.sources ?? {}).map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
          <select
            style={choice}
            aria-label="Sort insights"
            value={sort}
            onChange={(e) => {
              setCursor('');
              chooseSort(e.target.value);
            }}
          >
            <option value="saved">Recently saved</option>
            <option value="updated">Recently updated</option>
            <option value="title">Title</option>
          </select>
          <HStack gap={0} style={{marginLeft: compact ? 0 : 'auto'}}>
            {(
              [
                [false, 'Grid', Grid2X2],
                [true, 'List', List],
              ] as const
            ).map(([v, n, icon]) => (
              <Button
                key={n}
                label={n}
                size="sm"
                variant={list === v ? 'secondary' : 'ghost'}
                aria-pressed={list === v}
                icon={<Icon icon={icon} size="sm" />}
                onClick={() => setList(v)}
              />
            ))}
          </HStack>
        </HStack>
      )}
      {done !== key ? (
        <Text role="status">Loading saved insights…</Text>
      ) : error ? (
        <VStack role="alert">
          <Text>{error}</Text>
          <Button label="Retry library" onClick={refresh} />
        </VStack>
      ) : !data?.items.length ? (
        <VStack
          gap={3}
          style={{
            ...surface,
            padding: 'var(--spacing-8)',
            minHeight: '21rem',
            justifyContent: 'center',
            alignItems: 'center',
            textAlign: 'center',
          }}
        >
          <VStack
            style={{
              padding: 'var(--spacing-3)',
              borderRadius: 'var(--radius-full)',
              background: 'var(--workspace-card-blue)',
            }}
          >
            <Icon icon={BookMarked} />
          </VStack>
          <Heading level={2}>
            {data?.total ? 'No matching insights' : 'Keep the insights that matter.'}
          </Heading>
          <Text>
            {data?.total
              ? 'Try a different search or source.'
              : 'Save useful findings from your analyses and revisit them whenever you need.'}
          </Text>
          <Button
            variant="primary"
            style={{borderRadius: 'var(--radius-full)'}}
            label={data?.total ? 'Clear filters' : 'Start exploring'}
            onClick={() => {
              if (!data?.total) onNew();
              else {
                setCursor('');
                searchFor('');
                chooseSource('');
              }
            }}
          />
        </VStack>
      ) : (
        <VStack
          role="list"
          aria-label="Insight library"
          gap={4}
          style={{
            display: 'grid',
            gridTemplateColumns: `repeat(${list || compact ? 1 : two ? 2 : 3},minmax(0,1fr))`,
          }}
        >
          {data.items.map((item) => {
            const r = item.record,
              href = '#insights/' + r.insight_id;
            return (
              <VStack
                key={r.insight_id}
                role="listitem"
                gap={3}
                style={{
                  ...surface,
                  padding: 'var(--spacing-6)',
                  minWidth: 0,
                  flexDirection: list && !compact ? 'row' : 'column',
                  alignItems: list && !compact ? 'center' : undefined,
                }}
              >
                <VStack
                  style={{
                    ...surface,
                    background: 'var(--color-background-muted)',
                    padding: 'var(--spacing-3)',
                    justifyContent: 'center',
                    alignItems: 'center',
                    height: list ? '6rem' : '9.5rem',
                    width: list && !compact ? '10rem' : '100%',
                    overflow: 'hidden',
                  }}
                >
                  <InsightPlot item={item} />
                </VStack>
                <VStack gap={2} style={{flex: 1, minWidth: 0}}>
                  <HStack hAlign="between" vAlign="center">
                    <Text weight="medium" style={{overflowWrap: 'anywhere'}}>
                      {r.title}
                    </Text>
                    <Button
                      label={'Actions for ' + r.title}
                      isIconOnly
                      size="sm"
                      variant="ghost"
                      icon={<Icon icon={Ellipsis} size="sm" />}
                      aria-expanded={menu === r.insight_id}
                      onClick={() => setMenu(menu === r.insight_id ? '' : r.insight_id)}
                    />
                  </HStack>
                  {menu === r.insight_id && (
                    <HStack gap={2}>
                      <Button
                        size="sm"
                        label="Rename insight"
                        onClick={() => setManage({item, action: 'edit'})}
                      />
                      <Button
                        size="sm"
                        label="Delete insight"
                        onClick={() => setManage({item, action: 'delete'})}
                      />
                    </HStack>
                  )}
                  <Text type="supporting" style={{overflowWrap: 'anywhere'}}>
                    {r.description || 'Saved query result from ' + r.source_name + '.'}
                  </Text>
                  <Text type="supporting">{r.source_name}</Text>
                  <HStack
                    hAlign="between"
                    wrap="wrap"
                    gap={1}
                    style={{
                      marginTop: 'auto',
                      borderTop: 'var(--stitch-border)',
                      paddingTop: 'var(--spacing-2)',
                    }}
                  >
                    <Text
                      type="supporting"
                      style={{
                        ...surface,
                        padding: 'var(--spacing-1) var(--spacing-2)',
                        borderRadius: 'var(--radius-full)',
                      }}
                    >
                      {previewMetric(item) ?? item.row_count + ' rows'}
                    </Text>
                    <Text type="supporting">
                      {r.refreshed_at ? 'Refreshed' : 'Saved'} {stamp(r.refreshed_at ?? r.created_at)}
                    </Text>
                  </HStack>
                  <Button
                    label="Open insight →"
                    href={href}
                    variant="primary"
                    size="sm"
                    style={{borderRadius: 'var(--radius-full)'}}
                  />
                </VStack>
              </VStack>
            );
          })}
        </VStack>
      )}
      {data && done === key && (cursor || data.next_cursor) && (
        <HStack gap={2}>
          {cursor && <Button label="First page" onClick={() => setCursor('')} />}
          {data.next_cursor && <Button label="Next page" onClick={() => setCursor(data.next_cursor!)} />}
        </HStack>
      )}
      {manage && (
        <ManageInsight
          item={manage.item}
          action={manage.action}
          close={() => setManage(null)}
          onChange={refresh}
          onDelete={refresh}
        />
      )}
    </VStack>
  );
}
