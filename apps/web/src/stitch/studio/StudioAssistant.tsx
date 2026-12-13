import {useEffect, useRef, useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {TextArea} from '@astryxdesign/core/TextArea';
import {Selector} from '@astryxdesign/core/Selector';
import {WandSparkles, BookOpen, SlidersHorizontal, Wrench, Zap, Send, Sparkles} from 'lucide-react';
import {
  studioCommand,
  type CsvSourceResponse,
  type StudioSuggestion,
  type StudioAction,
} from '../../api';
import {mono, surface} from '../schemaStyles';
const actions = [
  ['generate', 'Generate SQL', 'Write a query from a question.', WandSparkles],
  ['explain', 'Explain query', 'Understand this SQL query.', BookOpen],
  ['modify', 'Modify query', 'Add filters, joins or calculations.', SlidersHorizontal],
  ['fix', 'Fix errors', 'Troubleshoot and correct issues.', Wrench],
  ['optimize', 'Optimize query', 'Improve performance and readability.', Zap],
] as const;
export function StudioAssistant({
  source,
  sql,
  locked,
  apply,
}: {
  source: CsvSourceResponse;
  sql: string;
  locked: boolean;
  apply: (v: string) => void;
}) {
  const [action, setAction] = useState<StudioAction>('generate'),
    [prompt, setPrompt] = useState(''),
    [provider, setProvider] = useState('local');
  const [proposal, setProposal] = useState<StudioSuggestion | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  const request = useRef(0);
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    request.current++;
    setProposal(null);
    setBusy(false);
    setError('');
  }, [sql, provider]);
  const generate =
    source.files.length > 1
      ? 'What is net revenue by customer segment?'
      : 'What is net revenue by region?';
  const filterColumn = source.catalog.relations
    .flatMap((r) => r.fields)
    .find((f) => /char|string/i.test(f.data_type))?.name;
  const prompts = [
    generate,
    'Limit to 10 rows',
    filterColumn ? `Filter ${filterColumn} = North` : 'Show first 3 rows',
  ];
  async function ask(mode = action, question = prompt) {
    const token = ++request.current;
    setBusy(true);
    setError('');
    setProposal(null);
    try {
      const answer = await studioCommand(source, 'assist', sql, {
        action: mode,
        prompt: question,
        use_model: provider === 'configured',
      });
      if (request.current === token) setProposal(answer);
    } catch (e) {
      if (request.current === token) setError(e instanceof Error ? e.message : 'Assistant unavailable.');
    } finally {
      if (request.current === token) setBusy(false);
    }
  }
  return (
    <VStack
      role="complementary"
      aria-label="AI Assistant"
      gap={3}
      style={{padding: 'var(--spacing-4)', height: '100%', minWidth: 0}}
    >
      <HStack gap={2} vAlign="center">
        <Icon icon={Sparkles} />
        <VStack gap={0}>
          <Text weight="medium">AI Assistant</Text>
          <Text type="supporting">Get help with your SQL query.</Text>
        </VStack>
      </HStack>
      <VStack gap={1} style={{borderTop: 'var(--stitch-border)', paddingTop: 'var(--spacing-3)'}}>
        {actions.map(([key, title, description, icon]) => (
          <Button
            key={key}
            label={title + ' ' + description}
            variant="secondary"
            isDisabled={busy || locked}
            onClick={() => {
              setAction(key);
              setProposal(null);
              setError('');
              if (key === 'explain' || key === 'fix' || key === 'optimize') void ask(key, '');
              else {
                setPrompt('');
                input.current?.focus();
              }
            }}
            style={{
              height: 'auto',
              textAlign: 'left',
              justifyContent: 'start',
              padding: 'var(--spacing-2)',
            }}
          >
            <HStack gap={2}>
              <Icon
                icon={icon}
                size="sm"
                style={{
                  color: `var(--stitch-icon-${{generate: 'blue', explain: 'sage', modify: 'peach', fix: 'peach', optimize: 'peach'}[key]})`,
                }}
              />
              <VStack gap={0}>
                <Text type="label">{title} </Text>
                <Text type="supporting">{description}</Text>
              </VStack>
            </HStack>
          </Button>
        ))}
      </VStack>
      {busy && <Text role="status">Preparing suggestion…</Text>}
      {error && <Text role="alert">{error}</Text>}
      {proposal && (
        <VStack
          gap={2}
          style={{...surface, background: 'var(--workspace-card-blue)', padding: 'var(--spacing-3)'}}
        >
          <Text type="label">{proposal.sql ? 'Proposed SQL change' : 'Query explanation'}</Text>
          <Text>{proposal.explanation}</Text>
          {proposal.sql && (
            <>
              <Text style={{...mono, whiteSpace: 'pre-wrap'}}>{proposal.sql}</Text>
              <Button
                label="Apply to editor"
                variant="primary"
                isDisabled={locked}
                onClick={() => {
                  apply(proposal.sql);
                  setProposal(null);
                }}
              />
            </>
          )}
          <Button label="Dismiss" variant="ghost" onClick={() => setProposal(null)} />
        </VStack>
      )}
      <Text type="supporting">Suggested prompts</Text>
      <VStack gap={1}>
        {prompts.map((p, i) => (
          <Button
            key={p}
            label={p}
            size="sm"
            isDisabled={busy || locked}
            style={{
              height: 'auto',
              padding: 'var(--spacing-2)',
              justifyContent: 'start',
              whiteSpace: 'normal',
              textAlign: 'left',
            }}
            onClick={() => {
              setAction(i ? 'modify' : 'generate');
              setPrompt(p);
              input.current?.focus();
            }}
          />
        ))}
      </VStack>
      <VStack gap={1} style={{marginTop: 'auto', paddingTop: 'var(--spacing-4)'}}>
        <Selector
          label="Assistant provider"
          value={provider}
          onChange={setProvider}
          size="sm"
          options={[
            {value: 'local', label: 'Local reviewed tools'},
            {value: 'configured', label: 'Configured AI provider'},
          ]}
        />
        {provider === 'configured' && (
          <Text type="supporting">Send the prompt, SQL and schema to your configured provider.</Text>
        )}
        <HStack vAlign="center" gap={1} style={{...surface, padding: 'var(--spacing-1)'}}>
          <TextArea
            ref={input}
            label="Assistant prompt"
            isLabelHidden
            value={prompt}
            onChange={setPrompt}
            placeholder={actions.find((a) => a[0] === action)?.[1] + '…'}
            rows={1}
            width="100%"
          />
          <Button
            label="Send prompt"
            isIconOnly
            variant="primary"
            icon={<Icon icon={Send} size="sm" />}
            isDisabled={!prompt.trim() || busy || locked}
            onClick={() => void ask()}
          />
        </HStack>
      </VStack>
    </VStack>
  );
}
