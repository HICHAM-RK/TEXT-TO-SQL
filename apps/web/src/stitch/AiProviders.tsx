import {useEffect, useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {
  disconnectAiProvider, readAiProviders, selectAiProvider, submitAiProvider,
  type AiConnectionTest, type AiProvider, type AiProviderDraft, type AiProviderStatus,
} from '../api';
import {surface} from './schemaStyles';

const fieldStyle = {
  width: '100%',
  minHeight: 'var(--stitch-space-40)',
  border: 'var(--stitch-border)',
  borderRadius: 'var(--radius-element)',
  background: 'var(--color-background-surface)',
  color: 'var(--color-text-primary)',
  padding: 'var(--spacing-2) var(--spacing-3)',
  font: 'inherit',
};

const dialogBodyStyle = {
  padding: 'var(--spacing-5)',
  maxHeight: 'min(70vh, 38rem)',
  overflowY: 'auto' as const,
};

const services = {
  openai: ['OpenAI', 'OpenAI API models', 'https://platform.openai.com/api-keys'],
  anthropic: ['Anthropic', 'Claude models', 'https://console.anthropic.com/settings/keys'],
  gemini: ['Google Gemini', 'Gemini through Google AI Studio', 'https://aistudio.google.com/apikey'],
  groq: ['Groq', 'Models hosted by Groq', 'https://console.groq.com/keys'],
  openrouter: ['OpenRouter', 'Models from multiple upstream providers', 'https://openrouter.ai/keys'],
  mistral: ['Mistral AI', 'Mistral API models', 'https://console.mistral.ai/api-keys'],
  deepseek: ['DeepSeek', 'DeepSeek API models', 'https://platform.deepseek.com/api_keys'],
  ollama: ['Ollama', 'Models running on this computer', ''],
} as const;

export function AiProviders() {
  const [profiles, setProfiles] = useState<AiProviderStatus[]>([]);
  const [draft, setDraft] = useState<AiProviderDraft | null>(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [showKey, setShowKey] = useState(false);
  const [models, setModels] = useState<string[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    readAiProviders(controller.signal).then(result => {
      if (!controller.signal.aborted) setProfiles(result);
    }).catch(cause => {
      if (!controller.signal.aborted) setError(cause.message);
    });
    return () => controller.abort();
  }, []);
  const active = profiles.find(profile => profile.default);
  const configure = (provider: AiProvider) => {
    const current = profiles.find(profile => profile.provider === provider);
    setDraft({provider, model:current?.model ?? '', local_endpoint:current?.local_endpoint ?? undefined});
    setShowKey(false);
    setModels([]);
    setNotice('');
    setError('');
  };
  function editDraft(changes: Partial<Omit<AiProviderDraft, 'provider'>>) {
    setDraft(current => current ? {...current, ...changes} : null);
    setNotice('');
    setError('');
  }
  const modelOptions = draft
    ? Array.from(new Set([...(draft.model ? [draft.model] : []), ...models]))
    : [];
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice('');
    setError('');
    try { await action(); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Provider request failed.'); }
    finally { setBusy(false); }
  }
  return <VStack gap={3} role="region" aria-label="AI Providers" style={{...surface, padding:'var(--spacing-5)'}}>
    <Heading level={2}>AI Providers</Heading>
    <Text>{active ? `${services[active.provider][0]} · ${active.model}` : 'Connect an AI provider to start analyzing your data.'}</Text>
    <Text type="supporting">AI requests share relevant questions and schema with your selected provider. Connection tests may consume credits. Configurations entered here are held in memory until the local API restarts.</Text>
    {!draft && error && <Text role="alert">{error}</Text>}
    {Object.entries(services).map(([id,[label, description]]) => {
      const provider = id as AiProvider;
      const profile = profiles.find(item => item.provider === provider);
      return <HStack key={id} wrap="wrap" gap={3} hAlign="between" vAlign="center" style={{paddingBlock:'var(--spacing-2)',borderBottom:'var(--stitch-border)'}}>
        <HStack gap={3} vAlign="center">
          <img alt="" src={new URL(`../assets/providers/${provider}.png`, import.meta.url).href}
            style={{width: 'var(--spacing-5)', height: 'var(--spacing-5)', objectFit: 'contain'}} />
        <VStack gap={0}>
          <Text weight="medium">{label}</Text>
          <Text type="supporting">{description} · {profile ? (profile.default ? 'Default' : 'Configured') : 'Disconnected'}</Text>
          {profile && <Text type="supporting">{profile.input_tokens.toLocaleString()} input tokens · {profile.output_tokens.toLocaleString()} output tokens this session</Text>}
        </VStack>
        </HStack>
        <HStack gap={2} wrap="wrap">
          <Button size="sm" label={profile ? `Edit ${label}` : `Configure ${label}`} isDisabled={busy} onClick={() => configure(provider)}/>
          {profile && !profile.default && <Button size="sm" label={`Set ${label} as default`} isDisabled={busy} onClick={() => void run(async () => setProfiles(await selectAiProvider(provider)))}/>}
          {profile && <Button size="sm" label={`Disconnect ${label}`} isDisabled={busy} onClick={() => void run(async () => {
            await disconnectAiProvider(provider);
            setProfiles(await readAiProviders());
          })}/>}
        </HStack>
      </HStack>;
    })}
    {draft && <Dialog isOpen width="min(94vw, 29rem)" onOpenChange={open => {if (!open && !busy) setDraft(null);}}>
      <DialogHeader title="Configure AI provider" onOpenChange={() => {if (!busy) setDraft(null);}}/>
      <VStack gap={3} style={dialogBodyStyle}>
        <VStack gap={1}>
          <Text type="label">Provider</Text>
          <Text>{services[draft.provider][0]}</Text>
        </VStack>
        {draft.provider === 'ollama'
          ? <label><VStack gap={1}><Text type="label">Ollama endpoint</Text><input style={fieldStyle} disabled={busy} placeholder="http://127.0.0.1:11434" value={draft.local_endpoint ?? ''} onChange={event => editDraft({local_endpoint: event.target.value || undefined})}/></VStack></label>
          : <VStack gap={2}>
              <label><VStack gap={1}><Text type="label">API key</Text><input style={fieldStyle} type={showKey ? 'text' : 'password'} autoComplete="off" disabled={busy} value={draft.api_key ?? ''} onChange={event => editDraft({api_key: event.target.value || undefined})}/></VStack></label>
              <Button size="sm" label={showKey ? 'Hide API key' : 'Show API key'} onClick={() => setShowKey(!showKey)}/>
              <a href={services[draft.provider][2]} target="_blank" rel="noreferrer">Create an API key</a>
            </VStack>}
        <label><VStack gap={1}><Text type="label">Model</Text><select
          style={fieldStyle}
          aria-label="Choose a model"
          disabled={busy || modelOptions.length === 0}
          value={draft.model}
          onChange={event => editDraft({model: event.target.value})}
        >
          <option value="">Choose a model</option>
          {modelOptions.map(model => <option key={model} value={model}>{model}</option>)}
        </select></VStack></label>
        {!models.length && <Text type="supporting">Choose “Load models” to see the models available for {services[draft.provider][0]}.</Text>}
        <Text type="supporting">Test the selected model to check compatibility. Testing may consume credits.</Text>
        {error && <Text role="alert">{error}</Text>}
        {notice && <Text role="status">{notice}</Text>}
        <HStack gap={2} wrap="wrap">
          <Button size="sm" label="Load models" isDisabled={busy} onClick={() => void run(async () => {
            const available = await submitAiProvider<string[]>('models',draft);
            setModels(available);
            setNotice(available.length ? `${available.length} models listed.` : 'This provider listed no models.');
          })}/>
          <Button size="sm" label="Test connection" isDisabled={busy || !draft.model.trim()} onClick={() => void run(async () => {
            const {input_tokens, output_tokens} = await submitAiProvider<AiConnectionTest>('test', draft);
            const usage = input_tokens || output_tokens
              ? ` Test used ${input_tokens.toLocaleString()} input and ${output_tokens.toLocaleString()} output tokens.`
              : '';
            setNotice('The model returned a valid structured response.' + usage);
          })}/>
          <Button size="sm" variant="primary" label="Save configuration" isDisabled={busy || !draft.model.trim()} onClick={() => void run(async () => {
            setProfiles(await submitAiProvider<AiProviderStatus[]>('save',draft));
            setDraft(null);
          })}/>
        </HStack>
      </VStack>
    </Dialog>}
  </VStack>;
}
