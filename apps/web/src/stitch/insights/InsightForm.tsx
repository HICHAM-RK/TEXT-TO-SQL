import {useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {TextInput} from '@astryxdesign/core/TextInput';
import {TextArea} from '@astryxdesign/core/TextArea';
import {saveHistoryPresentation, saveInsight, type InsightChart, type ReviewedQueryResponse} from '../../api';

type Values = {title: string; description: string; retain: boolean};
export function InsightForm({
  initial,
  edit = false,
  chart = true,
  onSubmit,
  close,
}: {
  initial: Values;
  edit?: boolean;
  chart?: boolean;
  onSubmit: (v: Values) => Promise<void>;
  close: () => void;
}) {
  const [values, set] = useState(initial),
    [busy, wait] = useState(false),
    [error, fail] = useState('');
  const dismiss = () => {
    if (!busy) close();
  };
  return (
    <Dialog
      isOpen
      onOpenChange={(v) => {
        if (!v) dismiss();
      }}
      width="min(94vw, 29rem)"
    >
      <DialogHeader title={edit ? 'Edit insight' : 'Save insight'} onOpenChange={dismiss} />
      <VStack gap={3} style={{padding: 'var(--spacing-5)'}}>
        <TextInput
          label="Insight title"
          value={values.title}
          onChange={(title) => set({...values, title: title.slice(0, 120)})}
        />
        <TextArea
          label="Description (optional)"
          value={values.description}
          onChange={(description) => set({...values, description})}
          maxLength={800}
        />
        {!edit && chart && (
          <label>
            <input
              type="checkbox"
              checked={values.retain}
              onChange={(e) => set({...values, retain: e.target.checked})}
            />{' '}
            Keep up to 10 chart labels and values after restart
          </label>
        )}
        {error && <Text role="alert">{error}</Text>}
        <HStack gap={2} hAlign="end">
          <Button label="Cancel" isDisabled={busy} onClick={dismiss} />
          <Button
            label={busy ? 'Saving…' : edit ? 'Save changes' : 'Save to library'}
            variant="primary"
            isDisabled={busy || !values.title.trim()}
            onClick={async () => {
              wait(true);
              fail('');
              try {
                await onSubmit(values);
              } catch (e) {
                fail(e instanceof Error ? e.message : 'Save failed.');
              } finally {
                wait(false);
              }
            }}
          />
        </HStack>
      </VStack>
    </Dialog>
  );
}
export function SaveInsight({
  query,
  historyView,
  chart = {kind: 'bar', category: 0, measure: 1},
}: {
  query: ReviewedQueryResponse;
  chart?: InsightChart;
  historyView?: string;
}) {
  const [draft, setDraft] = useState(''),
    [saved, setSaved] = useState('');
  const [savingView,setSavingView] = useState(false);
  const [viewNotice,setViewNotice] = useState('');
  if (query.session.state !== 'succeeded' || !query.result_summary) return null;
  const name = /^SQL Studio · /.test(query.question)
    ? 'Query on ' + (query.plan?.relation_names.join(', ') || 'CSV')
    : query.question;
  return (
    <HStack gap={2} vAlign="center">
      <Button size="sm" label="Save insight" onClick={() => setDraft(crypto.randomUUID())} />
      <Button size="sm" label="Save view to history" isDisabled={savingView} onClick={async()=>{
        setSavingView(true);
        try {await saveHistoryPresentation(query,historyView && historyView !== "Visualization" ? {...chart,kind:"table"} : chart); setViewNotice('History view saved.');}
        catch(error){setViewNotice(error instanceof Error ? error.message : 'Could not save this view.');}
        finally{setSavingView(false);}
      }}/>
      {viewNotice && <Text role="status">{viewNotice}</Text>}
      {saved && (
        <Text role="status">
          Insight saved. <a href={'#insights/' + saved}>View saved insight</a>
        </Text>
      )}
      {draft && (
        <InsightForm
          initial={{title: name.slice(0, 120), description: '', retain: false}}
          chart={chart.kind !== 'table'}
          close={() => setDraft('')}
          onSubmit={async (values) => {
            const result = await saveInsight(query.session.workspace_id, {
              insight_id: draft,
              session: query.session.session_id,
              revision: query.session.candidate_revision,
              title: values.title,
              description: values.description,
              chart,
              retain_preview: values.retain,
            });
            setSaved(result.record.insight_id);
            setDraft('');
          }}
        />
      )}
    </HStack>
  );
}
