import {useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {Text} from '@astryxdesign/core/Text';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {TextInput} from '@astryxdesign/core/TextInput';
import {FileInput} from '@astryxdesign/core/FileInput';
import {editCsvTable, type CsvSourceResponse} from '../api';

export function TableManagement({
  source,
  onChange,
}: {
  source: CsvSourceResponse;
  onChange: (source: CsvSourceResponse) => void;
}) {
  type Action = 'rename' | 'replace' | 'remove';
  const [edit, setEdit] = useState<{
    table: CsvSourceResponse['files'][number];
    action: Action;
  } | null>(null);
  const [name, setName] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  async function submit() {
    if (!edit || busy) return;
    wait(true);
    fail('');
    try {
      const updated = await editCsvTable(
        source,
        edit.table.table_id,
        edit.action,
        name,
        file,
      );
      setEdit(null);
      onChange(updated);
    } catch (cause) {
      fail(
        cause instanceof Error
          ? cause.message
          : 'Table change failed. Reopen the catalog and retry.',
      );
    } finally {
      wait(false);
    }
  }
  return (
    <VStack gap={2} role="region" aria-label="Imported tables">
      {source.files.map((table) => (
        <HStack key={table.table_id} gap={2} wrap="wrap" vAlign="center">
          <Text>
            {table.relation_name} · {table.row_count ?? 'Unknown'} rows
          </Text>
          {(['rename', 'replace', 'remove'] as const).map((action) => (
            <Button
              key={action}
              size="sm"
              label={action + ' ' + table.relation_name}
              variant="ghost"
              isDisabled={
                busy || (action === 'remove' && source.files.length === 1)
              }
              onClick={() => {
                setName(table.relation_name);
                setFile(null);
                fail('');
                setEdit({table, action});
              }}
            />
          ))}
        </HStack>
      ))}
      {edit && (
        <Dialog
          isOpen
          onOpenChange={(open) => {
            if (!open && !busy) setEdit(null);
          }}
        >
          <DialogHeader
            title={edit.action + ' ' + edit.table.relation_name}
            onOpenChange={() => {
              if (!busy) setEdit(null);
            }}
          />
          <VStack gap={3} style={{padding: 'var(--spacing-4)'}}>
            <Text>
              Changing this table requires a new catalog review. Existing
              queries remain linked to their original catalog.
            </Text>
            {edit.action === 'rename' && (
              <TextInput
                label="SQL table name"
                value={name}
                onChange={setName}
              />
            )}
            {edit.action === 'replace' && (
              <FileInput
                label="Replacement CSV file"
                accept=".csv"
                value={file}
                onChange={(f) => setFile(f instanceof File ? f : null)}
              />
            )}
            {error && <Text role="alert">{error}</Text>}
            <HStack gap={2}>
              <Button
                label="Cancel"
                isDisabled={busy}
                onClick={() => setEdit(null)}
              />
              <Button
                label={'Confirm ' + edit.action}
                variant={edit.action === 'remove' ? 'destructive' : 'primary'}
                isLoading={busy}
                isDisabled={
                  busy ||
                  (edit.action === 'replace' && !file) ||
                  (edit.action === 'rename' && !name.trim())
                }
                onClick={submit}
              />
            </HStack>
          </VStack>
        </Dialog>
      )}
    </VStack>
  );
}
