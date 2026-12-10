// Copyright (c) Meta Platforms, Inc. and affiliates.
import {useEffect, useState, type ReactNode} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text, Heading} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {Skeleton} from '@astryxdesign/core/Skeleton';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {readRuntimeSettings, type RuntimeSettings} from '../api';
import {defaultListView, saveLibraryLayout} from './libraryPreference';
import {surface} from './schemaStyles';

function Group({title, children}: {title: string; children: ReactNode}) {
  return (
    <VStack gap={3} role="region" aria-label={title} style={{...surface, padding: 'var(--spacing-5)'}}>
      <Heading level={2}>{title}</Heading>
      {children}
    </VStack>
  );
}
export default function WorkspaceSettings({sourceName}: {sourceName: string}) {
  const [list, setList] = useState(defaultListView);
  const [notice, setNotice] = useState('');
  const [config, setConfig] = useState<RuntimeSettings | null>(null);
  const [error, setError] = useState('');
  const [attempt, retry] = useState(0);
  const compact = useMediaQuery('(max-width: 767px)');
  useEffect(() => {
    const controller = new AbortController();
    readRuntimeSettings(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setConfig(result);
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError('Could not reach the workspace API. Check the connection and retry.');
      });
    return () => controller.abort();
  }, [attempt]);
  return (
    <VStack
      role="main"
      gap={5}
      style={{
        padding: compact ? 'var(--spacing-4)' : 'var(--spacing-8)',
        maxWidth: '56rem',
        width: '100%',
        marginInline: 'auto',
      }}
    >
      <VStack gap={1}>
        <Heading
          level={1}
          style={{
            fontFamily: 'var(--font-family-heading)',
            fontSize: 'var(--schema-title)',
            fontWeight: 400,
          }}
        >
          Settings
        </Heading>
        <Text type="supporting">
          Manage your workspace preferences and review how your data is queried and stored.
        </Text>
      </VStack>
      <Group title="General preferences">
        <label htmlFor="library-layout">Default saved insights view</label>
        <select
          id="library-layout"
          value={list ? 'list' : 'grid'}
          style={{...surface, padding: 'var(--spacing-2)', font: 'inherit', alignSelf: 'start'}}
          onChange={(event) => {
            const next = event.target.value === 'list';
            try {
              saveLibraryLayout(next);
              setList(next);
              setNotice('Preference saved on this browser.');
            } catch {
              setNotice('Browser storage is unavailable. The preference could not be saved.');
            }
          }}
        >
          <option value="grid">Grid</option>
          <option value="list">List</option>
        </select>
        <Text type="supporting">
          Applies when you open the library. You can switch views inside the library at any time.
        </Text>
        <Text type="supporting">Appearance · Light workspace theme</Text>
        {notice && <Text role="status">{notice}</Text>}
      </Group>
      <Group title="Data connections">
        <Text>Current source · {sourceName}</Text>
        <Text type="supporting">Manage CSV files and their reviewed catalog in Data sources.</Text>
        <Button label="Manage data sources" href="#sources" style={{alignSelf: 'start'}} />
      </Group>
      {error ? (
        <Group title="Configuration unavailable">
          <Text role="alert">{error}</Text>
          <Button
            label="Retry configuration"
            onClick={() => {
              setError('');
              retry((n) => n + 1);
            }}
          />
        </Group>
      ) : !config ? (
        <VStack gap={2} role="status">
          <Text>Loading server configuration…</Text>
          <Skeleton width="100%" height="4rem" />
        </VStack>
      ) : (
        <>
          <Group title="SQL assistant">
            <Text>
              {config.bedrock_configured
                ? 'Amazon Bedrock is configured for SQL Studio.'
                : 'SQL Studio uses local tools. Amazon Bedrock is unconfigured.'}
            </Text>
            <Text type="supporting">
              The server controls model configuration. Review each suggested SQL edit before applying it.
            </Text>
            <Button label="Open SQL Studio" href="#sql" style={{alignSelf:'start'}} />
          </Group>
          <Group title="Execution and validation">
            <Text>
              Up to {config.max_rows.toLocaleString()} rows per execution · {config.timeout_seconds}{' '}
              seconds
            </Text>
            <Text type="supporting">
              The server validates read-only SQL against the approved catalog. Each run requires
              approval. Editing SQL requires fresh validation and approval.
            </Text>
            <Text type="supporting">
              CSV upload limit · {(config.csv_max_file_bytes / (1024 * 1024)).toLocaleString()} MiB per
              file
            </Text>
          </Group>
          <Group title="Persistence and history">
            <Text>
              {config.metadata_storage === 'postgresql'
                ? 'Workspace metadata is stored in PostgreSQL.'
                : 'Workspace metadata is held in memory for this API process.'}
            </Text>
            <Text type="supporting">
              Full result rows are temporary. Removing a history entry preserves its audit record and
              independently saved insights.
            </Text>
            <HStack gap={2} wrap="wrap">
              <Button label="Manage query history" href="#history" />
              <Button label="Manage saved insights" href="#insights" />
            </HStack>
          </Group>
        </>
      )}
    </VStack>
  );
}
