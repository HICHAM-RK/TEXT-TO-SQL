import {useEffect, useRef, useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {Heading, Text} from '@astryxdesign/core/Text';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {editRelationship, type CsvSourceResponse} from '../api';
import {observedCardinality, type Link} from './relationshipDetails';
import {mono} from './schemaStyles';

const columnSelectStyle = {
  width: '100%',
  minHeight: 'var(--stitch-space-40)',
  border: 'var(--stitch-border)',
  borderRadius: 'var(--radius-element)',
  backgroundColor: 'var(--color-background-surface)',
  padding: 'var(--spacing-2) var(--spacing-3)',
  font: 'inherit',
};

export function RelationshipFacts({link}: {link: Link}) {
  const cardinality = observedCardinality(link);
  return (
    <VStack gap={1} style={{minWidth: 0}}>
      <Text style={mono}>{link.left_relation}.{link.left_field}</Text>
      <Text style={mono}>{link.right_relation}.{link.right_field}</Text>
      <Text type="supporting">
        {cardinality ? `Observed cardinality ${cardinality} (first column to second)` : 'Cardinality unknown'}
      </Text>
      <Text type="supporting">
        {link.evidence
          ? `${link.evidence.shared_distinct.toLocaleString()} shared distinct keys`
          : 'Shared key count unavailable'}
      </Text>
    </VStack>
  );
}

export function RelationshipEditor({
  source,
  onReview,
}: {
  source: CsvSourceResponse;
  onReview: (source: CsvSourceResponse) => void;
}) {
  const [open, setOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [left, setLeft] = useState('');
  const [right, setRight] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const firstColumn = useRef<HTMLSelectElement>(null);
  const addButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (adding) firstColumn.current?.focus();
  }, [adding]);
  const fields = source.catalog.relations.flatMap((table) =>
    table.fields.map((f) => ({
      table: table.name,
      name: f.name,
      type: f.data_type,
      key: JSON.stringify([table.name, f.name]),
    })),
  );
  const first = fields.find((f) => f.key === left);
  const second = fields.find((f) => f.key === right);
  async function change(reject?: string) {
    if (pending) return;
    const command = reject
      ? {reject}
      : first && second
        ? {
            fields: [first.table, first.name, second.table, second.name] as [
              string,
              string,
              string,
              string,
            ],
          }
        : null;
    if (!command) return;
    setPending(true);
    setError('');
    try {
      const updated = await editRelationship(source, command);
      setOpen(false);
      onReview(updated);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : 'Relationship update failed.',
      );
    } finally {
      setPending(false);
    }
  }
  if (source.files.length < 2) return null;
  return (
    <>
      <Button
        label="Manage relationships"
        variant="secondary"
        size="sm"
        onClick={() => {
          setAdding(false);
          setError('');
          setOpen(true);
        }}
      />
      {open && (
        <Dialog
          isOpen
          width="42rem"
          purpose={adding ? 'form' : 'info'}
          onOpenChange={(value) => {
            if (!pending) setOpen(value);
          }}
        >
          <DialogHeader
            title="Manage relationships"
            onOpenChange={() => {
              if (!pending) setOpen(false);
            }}
          />
          <VStack gap={3} style={{padding: 'var(--spacing-4)'}}>
            <Text type="supporting">
              Adding or rejecting a mapping opens a new catalog review. Confirm
              the relationships you want to use before running another query.
            </Text>
            {!adding && <>
              <HStack hAlign="between" vAlign="center" wrap="wrap" gap={2}>
                <Heading level={3}>Mappings</Heading>
                <Button ref={addButton} label="Add mapping" variant="primary" isDisabled={pending} onClick={() => {
                  setLeft('');
                  setRight('');
                  setError('');
                  setAdding(true);
                }} />
              </HStack>
              {source.relationship_proposals.length === 0
                ? <Text type="supporting">No mappings to review.</Text>
                : <VStack role="list" aria-label="Relationship mappings" gap={0}>
                  {source.relationship_proposals.map((p) => (
                    <HStack key={p.proposal_id} role="listitem" wrap="wrap" vAlign="center" gap={2}
                      hAlign="between" style={{paddingBlock: 'var(--spacing-3)', borderTop: 'var(--stitch-border)'}}>
                      <VStack gap={1} style={{minWidth: 0}}>
                        <Text weight="medium">
                          {source.catalog.relationship_ids.includes(p.proposal_id) ? 'Approved' : 'Proposed'}
                          {p.manual ? ' · Manual mapping' : ' · Inferred mapping'}
                        </Text>
                        <RelationshipFacts link={p} />
                      </VStack>
                      <Button
                        isDisabled={pending}
                        variant="secondary"
                        label="Reject"
                        aria-label={`Reject ${p.left_relation}.${p.left_field} ↔ ${p.right_relation}.${p.right_field}`}
                        onClick={() => void change(p.proposal_id)}
                      />
                    </HStack>
                  ))}
                </VStack>}
            </>}
            {adding && <>
            <Heading level={3}>Add mapping</Heading>
            <VStack gap={1}>
              <label htmlFor="left-key">First column</label>
              <select
                ref={firstColumn}
                id="left-key"
                style={columnSelectStyle}
                value={left}
                disabled={pending}
                onChange={(event) => {
                  setLeft(event.target.value);
                  setRight('');
                }}
              >
                <option value="">Choose a column</option>
                {fields.map((f) => (
                  <option key={f.key} value={f.key}>
                    {f.table}.{f.name}
                  </option>
                ))}
              </select>
            </VStack>
            <VStack gap={1}>
              <label htmlFor="right-key">Matching column</label>
              <select
                id="right-key"
                style={columnSelectStyle}
                disabled={!first || pending}
                value={right}
                onChange={(event) => setRight(event.target.value)}
              >
                <option value="">Choose a column</option>
                {fields
                  .filter((f) => f.table !== first?.table && f.type === first?.type)
                  .map((f) => (
                    <option key={f.key} value={f.key}>
                      {f.table}.{f.name}
                    </option>
                  ))}
              </select>
            </VStack>
            <HStack gap={2} hAlign="end" wrap="wrap">
              <Button label="Back to mappings" isDisabled={pending} onClick={() => {
                setError('');
                setAdding(false);
                requestAnimationFrame(() => addButton.current?.focus());
              }} />
              <Button
                label="Propose mapping"
                variant="primary"
                isLoading={pending}
                isDisabled={!second || pending}
                onClick={() => void change()}
              />
            </HStack>
            </>}
            {error && <Text role="alert">{error}</Text>}
          </VStack>
        </Dialog>
      )}
    </>
  );
}
