import {lazy, Suspense, useEffect, useState} from 'react';

import {AlertDialog} from '@astryxdesign/core/AlertDialog';
import {AppShell} from '@astryxdesign/core/AppShell';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Skeleton} from '@astryxdesign/core/Skeleton';
import {Section} from '@astryxdesign/core/Section';
import {TopNav, TopNavHeading} from '@astryxdesign/core/TopNav';
import {useAnnounce, useMediaQuery} from '@astryxdesign/core/hooks';
import type {StepStatus} from '@astryxdesign/core/Stepper';

import {
  ArrowPathIcon,
  ShieldCheckIcon,
  TrashIcon,
} from '@heroicons/react/24/outline';

import {QueryArtifactPanel} from './QueryArtifactPanel';
import type {ProgressEvent, ReviewedQueryResponse} from './api';
import {StitchLandingPage as LandingPage} from './stitch/StitchLandingPage';
import type {ArtifactView} from './QueryArtifactPanel';
import {QueryConversation} from './QueryConversation';
import {QuestionComposer} from './QuestionComposer';
import {StitchWorkspaceHome} from './stitch/WorkspaceHome';
import {StitchWorkspaceShell} from './stitch/WorkspaceShell';
import {DataSources} from './stitch/DataSources';
import {StitchAnalysisWorkspace} from './stitch/AnalysisWorkspace';
import {SourceOnboarding} from './SourceOnboarding';
import {useCsvJourney, REVIEWED_QUESTION, REVIEWED_JOIN_QUESTION} from './useCsvJourney';
import {ProductNav, WorkflowSummary} from './WorkspaceNavigation';
import type {WorkspaceView} from './WorkspaceNavigation';

const WorkspaceSettings = lazy(() => import('./stitch/Settings'));
const Insights = lazy(()=>import('./stitch/insights/Insights'));
const QueryHistory = lazy(() => import('./stitch/history/QueryHistory'));
const SqlStudio = lazy(() => import('./stitch/studio/SqlStudio'));
const SchemaExplorer = lazy(async () => {
  const module = await import('./stitch/SchemaExplorer');
  return {default: module.SchemaExplorer};
});

function currentRoute() {
  const hash = window.location.hash;
  if (['', '#home', '#product', '#features', '#how-it-works', '#trust', '#demo'].includes(hash)) return '#home';
  if (['#ask', '#sources', '#schema', '#sql', '#sql-from-analysis', '#history', '#settings'].includes(hash) || /^#insights(?:\/[^/]+)?$/.test(hash)) return hash;
  return null;
}

export default function App() {
  const journey = useCsvJourney();
  const [draft, setDraft] = useState('');
  const [route, setRoute] = useState(() => currentRoute() ?? '#home');
  useEffect(() => {
    const updateRoute = () => {
      const next = currentRoute();
      if (next) setRoute(next);
    };
    window.addEventListener('hashchange', updateRoute);
    return () => window.removeEventListener('hashchange', updateRoute);
  }, []);
  const [view, setView] = useState<ArtifactView>('sql');
  const [workspaceView, setWorkspaceView] = useState<WorkspaceView>('conversation');
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [composerVersion, setComposerVersion] = useState(0);
  const isCompact = useMediaQuery('(max-width: 1199px)');
  const isNarrow = useMediaQuery('(max-width: 479px)');
  const announce = useAnnounce({hasReplace: true});
  const activeStep = workflowStep(journey.query, journey.progressEvents);
  const activeStatus = workflowStatus(journey.query);
  const isWorkspaceBusy = [
    'uploading',
    'adding_file',
    'activating',
    'submitting',
    'executing',
    'deleting',
  ].includes(journey.phase);

  useEffect(() => {
    if (journey.phase === 'awaiting_approval') {
      announce('Reviewed SQL is ready and awaits your approval.');
    } else if (journey.phase === 'succeeded') {
      announce(
        `Query succeeded with ${journey.query?.result_summary?.row_count ?? 0} result rows.`,
      );
    }
  }, [announce, journey.phase, journey.query?.result_summary?.row_count]);

  const runQuery = async () => {
    await journey.approveAndExecute();
    setView('results');
    if (isCompact) setWorkspaceView('review');
  };

  const resetQuery = () => {
    setDraft('');
    setComposerVersion(version => version + 1);
    journey.resetAnalysis();
    setView('sql');
    setWorkspaceView('conversation');
  };

  const deleteSource = async () => {
    try {
      await journey.deleteSource();
      setDraft('');
      setIsDeleteOpen(false);
      setView('sql');
      setWorkspaceView('conversation');
      announce('CSV source and derived state deleted.');
    } catch {
      announce('CSV source could not be deleted.', 'assertive');
    }
  };

  if (route === '#home') return <LandingPage />;
  if (route === '#settings') {
    const source = journey.source;
    const sourceName = source?.files.map(file => file.original_name).join(', ') || 'No active source';
    return <StitchWorkspaceShell settings sourceName={sourceName} approved={source?.source.status === 'active'}
      onNewAnalysis={() => {resetQuery(); window.location.hash='ask';}}>
      <Suspense fallback={<VStack role="status" gap={3} style={{padding:"var(--spacing-5)"}}>Opening settings…<Skeleton height="4rem" /></VStack>}>
        <WorkspaceSettings sourceName={sourceName}/>
      </Suspense>
    </StitchWorkspaceShell>;
  }
  if (route==='#insights'||route.startsWith('#insights/')){
    const source=journey.source;
    const newAnalysis=()=>{resetQuery();window.location.hash='ask'};
    return <StitchWorkspaceShell insights approved={source?.source.status==='active'} sourceName={source?.files.map(f=>f.original_name).join(', ')||'Local workspace'} onNewAnalysis={newAnalysis}>
      <Suspense fallback={<VStack role="status" gap={3} style={{padding:"var(--spacing-5)"}}>Opening saved insights…<Skeleton height="4rem" /></VStack>}>
        <Insights id={route.split('/')[1]} onNew={newAnalysis} onOpen={async(source,query,studio)=>{
          await journey.restoreHistoricalQuery(source,query);setWorkspaceView('review');setView('sql');window.location.hash=studio?'sql-from-analysis':'ask';
        }}/>
      </Suspense>
    </StitchWorkspaceShell>;
  }
  if (route === '#history') {
    const source=journey.source;
    return <StitchWorkspaceShell history approved={source?.source.status === 'active'}
      sourceName={source?.files.map(f=>f.original_name).join(', ') || 'Local workspace'}
      onNewAnalysis={()=>{resetQuery();window.location.hash='ask';}}>
      <Suspense fallback={<VStack role="status" gap={3} style={{padding:"var(--spacing-5)"}}>Opening query history…<Skeleton height="4rem" /></VStack>}>
        <QueryHistory onOpen={async (source, query, studio)=>{
          await journey.restoreHistoricalQuery(source,query);
          setWorkspaceView('review');setView('sql');
          window.location.hash=studio?'sql-from-analysis':'ask';
        }}/>
      </Suspense>
    </StitchWorkspaceShell>;
  }
  if (route === '#sql' || route === '#sql-from-analysis') {
    const source = journey.source;
    return <StitchWorkspaceShell studio approved={source?.source.status === 'active'}
      sourceName={source?.files.map(file => file.original_name).join(', ') || 'No active source'}
      onNewAnalysis={() => {resetQuery(); window.location.hash = 'ask';}}>
      <Suspense fallback={<VStack role="status" gap={3} style={{padding:"var(--spacing-5)"}}>Opening SQL Studio…<Skeleton height="4rem" /></VStack>}>
        <SqlStudio key={source?.source.source_id} source={source} imported={route === '#sql-from-analysis' ? journey.query : null} />
      </Suspense>
    </StitchWorkspaceShell>;
  }
  if (route === '#schema') {
    const source = journey.source;
    return <StitchWorkspaceShell schema approved={source?.source.status === 'active'}
      sourceName={source?.files.map(file => file.original_name).join(', ') || 'No active source'}
      onNewAnalysis={() => {resetQuery(); window.location.hash = 'ask';}}>
      <Suspense fallback={<VStack role="status" gap={3} style={{padding:"var(--spacing-5)"}}>Opening schema explorer…<Skeleton height="4rem" /></VStack>}>
        <SchemaExplorer key={source?.source.source_id} source={source}
          onAsk={name => {
            resetQuery();
            setDraft(`Show me a summary of ${name}`);
            window.location.hash = 'ask';
          }} />
      </Suspense>
    </StitchWorkspaceShell>;
  }
  if (route === '#sources') {
    return <StitchWorkspaceShell sources approved={journey.source?.source.status === 'active'}
      sourceName={journey.source?.files.map(file => file.original_name).join(', ') || 'No active source'}
      onNewAnalysis={() => {resetQuery(); window.location.hash = 'ask';}}>
      <DataSources onSelect={journey.selectCollection} source={journey.source} phase={journey.phase} error={journey.error}
        busy={isWorkspaceBusy} onDelete={() => setIsDeleteOpen(true)} onUpload={journey.upload}
        onAddFile={journey.addFile} onActivate={journey.activateCatalog} />
      <AlertDialog isOpen={isDeleteOpen} onOpenChange={setIsDeleteOpen} title="Delete this CSV source?"
        description="This permanently removes the uploaded files and derived state."
        actionLabel="Delete CSV source" cancelLabel="Keep source" onAction={deleteSource} isActionLoading={journey.phase === 'deleting'} />
    </StitchWorkspaceShell>;
  }
  if (route === '#ask' && journey.source?.source.status === 'active' && journey.query != null) {
    return <StitchWorkspaceShell analysis sourceName={journey.source.files.map(file => file.original_name).join(' · ')} onNewAnalysis={resetQuery}>
      <StitchAnalysisWorkspace suggestedQuestion={journey.source.files.length > 1 ? REVIEWED_JOIN_QUESTION : REVIEWED_QUESTION} workflow={<VStack role="region" aria-label="Analysis workflow status"><WorkflowSummary activeStep={activeStep} activeStatus={activeStatus} isCompact={false} workspaceView={workspaceView} onWorkspaceViewChange={setWorkspaceView} hasQuery candidateRevision={null} /></VStack>} query={journey.query} view={view} onViewChange={setView} onRun={runQuery} isCompact={isCompact} isExecuting={journey.phase === 'executing'} error={journey.error} resultPage={journey.resultPage} resultError={journey.resultError} onResultPageChange={journey.changeResultPage} progressEvents={journey.progressEvents} isProgressConnected={journey.isProgressConnected} feedback={journey.feedback} isSubmittingFeedback={journey.isSubmittingFeedback} onReviseSql={journey.reviseSql} onSubmitFeedback={journey.submitFeedback} isSubmittingRevision={journey.phase === 'submitting'} onAsk={journey.askQuestion} />
      <HStack gap={2}><Button label="Reset analysis" variant="ghost" onClick={resetQuery} isDisabled={isWorkspaceBusy} /><Button label="Delete source" variant="ghost" onClick={() => setIsDeleteOpen(true)} isDisabled={isWorkspaceBusy} /></HStack>
      <AlertDialog isOpen={isDeleteOpen} onOpenChange={setIsDeleteOpen} title="Delete this CSV source?" description="This permanently removes the uploaded files and derived state." actionLabel="Delete CSV source" cancelLabel="Keep source" isActionLoading={journey.phase === 'deleting'} onAction={deleteSource} />
    </StitchWorkspaceShell>;
  }
  if (route === '#ask' && journey.source?.source.status === 'active' && journey.query == null) {
    return <StitchWorkspaceShell sourceName={journey.source.files.map(file => file.original_name).join(' · ')} onNewAnalysis={resetQuery}>
      <StitchWorkspaceHome draft={draft} key={composerVersion} source={journey.source} phase={journey.phase} error={journey.error} onSubmit={journey.askQuestion} />
    </StitchWorkspaceShell>;
  }
  return (
    <AppShell
      height="fill"
      variant="section"
      contentPadding={0}
      sideNav={<ProductNav route={route} />}
      topNav={
        <TopNav
          label="Product navigation"
          heading={
            <TopNavHeading
              heading={
                route === '#sources'
                  ? 'Data source'
                  : journey.query == null
                    ? 'New analysis'
                    : 'Analysis review'
              }
              logo={<Icon icon={ShieldCheckIcon} size="md" />}
            />
          }
          endContent={
            <HStack gap={2} vAlign="center">
              <Button
                label="Delete source"
                variant="ghost"
                size="sm"
                icon={<Icon icon={TrashIcon} size="sm" />}
                isIconOnly={isNarrow}
                tooltip={isNarrow ? 'Delete source' : undefined}
                isDisabled={journey.source == null || isWorkspaceBusy}
                onClick={() => setIsDeleteOpen(true)}
              />
              <Button
                label="Reset analysis"
                variant="ghost"
                size="sm"
                icon={<Icon icon={ArrowPathIcon} size="sm" />}
                isIconOnly={isNarrow}
                tooltip={isNarrow ? 'Reset analysis' : undefined}
                isDisabled={journey.source == null || isWorkspaceBusy}
                onClick={resetQuery}
              />
              <Avatar name="Local workspace" size="sm" />
            </HStack>
          }
        />
      }>
      <AlertDialog
        isOpen={isDeleteOpen}
        onOpenChange={setIsDeleteOpen}
        title="Delete this CSV source?"
        description="This permanently removes the uploaded file and its derived DuckDB state. Existing Query Sessions will no longer be executable."
        actionLabel="Delete CSV source"
        cancelLabel="Keep source"
        isActionLoading={journey.phase === 'deleting'}
        onAction={deleteSource}
      />
      <VStack height="100%">
        <WorkflowSummary
          activeStep={activeStep}
          activeStatus={activeStatus}
          isCompact={isCompact}
          workspaceView={workspaceView}
          onWorkspaceViewChange={setWorkspaceView}
          hasQuery={journey.query != null}
          candidateRevision={journey.query?.session.candidate_revision ?? null}
        />
        <StackItem size="fill" isScrollable={journey.query == null}>
          {route === '#sources' || journey.source?.source.status !== 'active' ? (
            <SourceOnboarding
              source={journey.source}
              phase={journey.phase}
              error={journey.error}
              onUpload={journey.upload}
              onAddFile={journey.addFile}
              onActivate={async (ids) => {
                await journey.activateCatalog(ids);
                window.location.hash = 'ask';
              }}
            />
          ) : journey.query == null ? (
            <QuestionComposer
              source={journey.source}
              phase={journey.phase}
              error={journey.error}
              onSubmit={journey.askQuestion}
            />
          ) : isCompact ? (
            <Section variant="transparent" height="100%" padding={0}>
              {workspaceView === 'conversation' ? (
                <QueryConversation query={journey.query} />
              ) : (
                <QueryArtifactPanel
                  query={journey.query}
                  view={view}
                  onViewChange={setView}
                  onRun={runQuery}
                  isCompact
                  isExecuting={journey.phase === 'executing'}
                  error={journey.error}
                  resultPage={journey.resultPage}
                  resultError={journey.resultError}
                  onResultPageChange={journey.changeResultPage}
                  progressEvents={journey.progressEvents}
                  isProgressConnected={journey.isProgressConnected}
                  feedback={journey.feedback}
                  isSubmittingFeedback={journey.isSubmittingFeedback}
                  onReviseSql={journey.reviseSql}
                  onSubmitFeedback={journey.submitFeedback}
                  isSubmittingRevision={journey.phase === 'submitting'}
                />
              )}
            </Section>
          ) : (
            <HStack height="100%">
              <StackItem size="static">
                <Section
                  variant="transparent"
                  width="var(--editorial-rail)"
                  height="100%"
                  padding={0}
                  dividers={['end']}>
                  <QueryConversation
                    query={journey.query}
                  />
                </Section>
              </StackItem>
              <StackItem size="fill">
                <QueryArtifactPanel
                  query={journey.query}
                  view={view}
                  onViewChange={setView}
                  onRun={runQuery}
                  isCompact={false}
                  isExecuting={journey.phase === 'executing'}
                  error={journey.error}
                  resultPage={journey.resultPage}
                  resultError={journey.resultError}
                  onResultPageChange={journey.changeResultPage}
                  progressEvents={journey.progressEvents}
                  isProgressConnected={journey.isProgressConnected}
                  feedback={journey.feedback}
                  isSubmittingFeedback={journey.isSubmittingFeedback}
                  onReviseSql={journey.reviseSql}
                  onSubmitFeedback={journey.submitFeedback}
                  isSubmittingRevision={journey.phase === 'submitting'}
                />
              </StackItem>
            </HStack>
          )}
        </StackItem>
      </VStack>
    </AppShell>
  );
}

function workflowStep(
  query: ReviewedQueryResponse | null,
  progressEvents: ProgressEvent[],
): number {
  const latestStage = progressEvents.at(-1)?.stage;
  if (latestStage != null) {
    return {
      understand: 0,
      retrieve: 1,
      plan: 2,
      validate: 3,
      explain: 4,
      await_approval: 5,
      execute: 6,
    }[latestStage];
  }
  switch (query?.session.state) {
    case 'retrieving':
      return 1;
    case 'planning':
      return 2;
    case 'validating':
    case 'blocked':
    case 'needs_clarification':
      return 3;
    case 'awaiting_approval':
      return 5;
    case 'executing':
    case 'succeeded':
    case 'failed':
      return 6;
    default:
      return 0;
  }
}

function workflowStatus(query: ReviewedQueryResponse | null): StepStatus | undefined {
  switch (query?.session.state) {
    case 'succeeded':
      return 'success';
    case 'failed':
      return 'error';
    case 'blocked':
    case 'needs_clarification':
    case 'abstained':
      return 'warning';
    default:
      return undefined;
  }
}
