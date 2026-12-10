import {Button} from '@astryxdesign/core/Button';
import {HStack} from '@astryxdesign/core/Layout';
import {useEffect, useId, useRef, useState} from 'react';
import {Text} from '@astryxdesign/core/Text';
import {AlertDialog} from '@astryxdesign/core/AlertDialog';
import {changeInsight, deleteInsight, type InsightCard} from '../../api';
import {InsightForm} from './InsightForm';
export function ManageInsight({
  item,
  onChange,
  onDelete,
  action,
  close,
  inline = false,
}: {
  inline?: boolean;
  item: InsightCard;
  onChange: (i: InsightCard) => void;
  onDelete: () => void;
  action: string;
  close: () => void;
}) {
  const [error, setError] = useState(''),
    [busy, wait] = useState(false);
  const titleId = useId();
  const confirmRegion = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!inline || action !== 'delete') return;
    const trigger = document.activeElement;
    confirmRegion.current?.querySelector('button')?.focus();
    return () => {
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
    };
  }, [inline, action]);
  if (action === 'edit')
    return (
      <InsightForm
        edit
        initial={{
          title: item.record.title,
          description: item.record.description,
          retain: item.record.retain_preview,
        }}
        close={close}
        onSubmit={async (v) => {
          onChange(
            await changeInsight(item.record, 'edit', {title: v.title, description: v.description}),
          );
          close();
        }}
      />
    );
  async function remove() {
    if (busy) return;
    wait(true);
    try {
      await deleteInsight(item.record);
      onDelete();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Deletion failed.');
    } finally {
      wait(false);
    }
  }
  if (action === 'delete' && inline)
    return (
      <HStack
        ref={confirmRegion}
        role="alertdialog"
        aria-labelledby={titleId}
        gap={2}
        wrap="wrap"
        vAlign="center"
        style={{
          padding: 'var(--spacing-3)',
          borderRadius: 'var(--radius-md)',
          background: 'var(--workspace-card-peach)',
        }}
        onKeyDown={(e) => {
          if (e.key === 'Escape' && !busy) close();
        }}
      >
        <Text id={titleId} weight="medium">
          Remove this insight from your Saved Insights library?
        </Text>
        <HStack gap={2} style={{marginLeft: 'auto'}}>
          <Button size="sm" label="Cancel" isDisabled={busy} onClick={close} />
          <Button
            size="sm"
            variant="destructive"
            label="Confirm delete"
            isDisabled={busy}
            onClick={remove}
          />
        </HStack>
        {error && <Text role="alert">{error}</Text>}
      </HStack>
    );
  if (action === 'delete')
    return (
      <>
        <AlertDialog
          isOpen
          onOpenChange={(v) => {
            if (!v && !busy) close();
          }}
          title="Delete saved insight?"
          description={
            'Remove “' + item.record.title + '” from your library? The original query remains available.'
          }
          cancelLabel="Cancel"
          actionLabel="Confirm delete"
          onAction={remove}
        />
        {error && <Text role="alert">{error}</Text>}
      </>
    );
  return null;
}
