import {useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {Text} from '@astryxdesign/core/Text';
import {VStack} from '@astryxdesign/core/Layout';
import {editRelationship, type CsvSourceResponse} from '../api';

export function RelationshipEditor({
  source,
  onReview,
}: {
  source: CsvSourceResponse;
  onReview: (source: CsvSourceResponse) => void;
}) {
  const [open, setOpen] = useState(false);
  const [left, setLeft] = useState('');
  const [right, setRight] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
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
        onClick={() => setOpen(true)}
      />
      {open && (
        <Dialog
          isOpen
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
            <Text>
              Adding or rejecting a mapping opens a new catalog review. Confirm
              the relationships you want to use before running another query.
            </Text>
            {source.relationship_proposals.map((p) => (
              <Button
                key={p.proposal_id}
                isDisabled={pending}
                variant="ghost"
                label={`Reject ${p.left_relation}.${p.left_field} ↔ ${p.right_relation}.${p.right_field}`}
                onClick={() => void change(p.proposal_id)}
              />
            ))}
            <label htmlFor="left-key">First column</label>
            <select
              id="left-key"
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
            <label htmlFor="right-key">Matching column</label>
            <select
              id="right-key"
              disabled={!first || pending}
              value={right}
              onChange={(event) => setRight(event.target.value)}
            >
              <option value="">Choose a column</option>
              {fields
                .filter(
                  (f) => f.table !== first?.table && f.type === first?.type,
                )
                .map((f) => (
                  <option key={f.key} value={f.key}>
                    {f.table}.{f.name}
                  </option>
                ))}
            </select>
            {error && <Text role="alert">{error}</Text>}
            <Button
              label="Propose mapping"
              isDisabled={!second || pending}
              onClick={() => void change()}
            />
          </VStack>
        </Dialog>
      )}
    </>
  );
}
