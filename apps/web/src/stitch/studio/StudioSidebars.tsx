import {useState, type PointerEvent} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {Text} from '@astryxdesign/core/Text';
import {TextInput} from '@astryxdesign/core/TextInput';
import {ChevronRight, ChevronDown, CornerDownLeft, Search} from 'lucide-react';
import type {CsvSourceResponse} from '../../api';
import {mono} from '../schemaStyles';
export function StudioSchema({
  source,
  insert,
  locked,
}: {
  source: CsvSourceResponse;
  insert: (value: string) => void;
  locked: boolean;
}) {
  const [search, setSearch] = useState(''),
    [expanded, setExpanded] = useState(new Set([source.catalog.relations[0]?.name]));
  const needle = search.trim().toLowerCase();
  const tables = source.catalog.relations.filter((t) =>
    [t.name, ...t.fields.map((f) => f.name)].some((v) => v.toLowerCase().includes(needle)),
  );
  const quote = (s: string) => '"' + s.replaceAll('"', '""') + '"';
  return (
    <VStack gap={2} style={{padding: 'var(--spacing-4)', minWidth: 0}}>
      <HStack hAlign="between" vAlign="center">
        <Text weight="medium">Database schema</Text>
        <Text type="supporting">CSV</Text>
      </HStack>
      <TextInput
        label="Search tables and columns"
        isLabelHidden
        placeholder="Search tables & columns…"
        startIcon={Search}
        value={search}
        onChange={setSearch}
      />
      {!tables.length && <Text type="supporting">No matching fields or tables.</Text>}
      {tables.map((t) => {
        const open = expanded.has(t.name) || !!needle;
        return (
          <VStack gap={0} key={t.name}>
            <HStack gap={0} vAlign="center">
              <Button
                label={t.name}
                icon={<Icon icon={open ? ChevronDown : ChevronRight} size="sm" />}
                variant={open ? 'secondary' : 'ghost'}
                size="sm"
                aria-expanded={open}
                onClick={() =>
                  setExpanded((old) => {
                    const next = new Set(old);
                    if (next.has(t.name)) next.delete(t.name);
                    else next.add(t.name);
                    return next;
                  })
                }
                style={{flex: 1, justifyContent: 'start', fontFamily: 'var(--schema-mono)'}}
              />
              <Button
                label={'Insert table ' + t.name}
                isDisabled={locked}
                size="sm"
                isIconOnly
                variant="ghost"
                icon={<Icon icon={CornerDownLeft} size="sm" />}
                onClick={() => insert(quote(t.name))}
              />
            </HStack>
            {open &&
              t.fields
                .filter(
                  (f) =>
                    !needle ||
                    t.name.toLowerCase().includes(needle) ||
                    f.name.toLowerCase().includes(needle),
                )
                .map((f) => (
                  <Button
                    key={f.name}
                    label={'Insert column ' + f.name + ' ' + f.data_type.toLowerCase()}
                    variant="ghost"
                    size="sm"
                    isDisabled={locked}
                    onClick={() => insert(quote(f.name))}
                    style={{
                      width: '100%',
                      justifyContent: 'start',
                      height: 'auto',
                      padding: 'var(--spacing-1) var(--spacing-2)',
                    }}
                  >
                    <HStack hAlign="between" gap={1} width="100%">
                      <Text style={mono}>{f.name} </Text>
                      <Text type="supporting" style={mono}>
                        {f.data_type.toLowerCase()}
                      </Text>
                    </HStack>
                  </Button>
                ))}
          </VStack>
        );
      })}
    </VStack>
  );
}
export function ResizeHandle({
  side,
  width,
  resize,
}: {
  side: 'schema' | 'assistant';
  width: number;
  resize: (value: number) => void;
}) {
  const sign = side === 'schema' ? 1 : -1;
  function move(e: PointerEvent<HTMLElement>) {
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      const start = Number(e.currentTarget.dataset.start);
      const original = Number(e.currentTarget.dataset.width);
      resize(original + sign * (e.clientX - start));
    }
  }
  return (
    <VStack
      role="separator"
      aria-label={'Resize ' + side}
      aria-orientation="vertical"
      aria-valuenow={Math.round(width)}
      aria-valuemin={160}
      aria-valuemax={410}
      tabIndex={0}
      style={{
        width: '0.3rem',
        flexShrink: 0,
        borderLeft: 'var(--stitch-border)',
        cursor: 'col-resize',
        touchAction: 'none',
      }}
      onPointerDown={(e) => {
        e.currentTarget.dataset.start = String(e.clientX);
        e.currentTarget.dataset.width = String(width);
        e.currentTarget.setPointerCapture(e.pointerId);
      }}
      onPointerMove={move}
      onKeyDown={(e) => {
        if (['ArrowLeft', 'ArrowRight'].includes(e.key)) {
          e.preventDefault();
          resize(width + sign * (e.key === 'ArrowRight' ? 12 : -12));
        }
      }}
    />
  );
}
