import {AiInterpretation} from './AiInterpretation';
import {useAiProvider} from './useAiProvider';
import {SaveInsight} from './insights/InsightForm';
import {useRef, useState, type ComponentProps, type ReactNode} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Grid, GridSpan} from '@astryxdesign/core/Grid';
import {Heading, Text} from '@astryxdesign/core/Text';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Button} from '@astryxdesign/core/Button';
import {Banner} from '@astryxdesign/core/Banner';
import {TextArea} from '@astryxdesign/core/TextArea';
import {Collapsible} from '@astryxdesign/core/Collapsible';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {Icon} from '@astryxdesign/core/Icon';
import {ArrowUp, Database, Download, UserRound} from 'lucide-react';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import type {QueryArtifactPanel} from '../QueryArtifactPanel';
import {reviewedQueryExportUrl} from '../api';
import {WORKSPACE_ID} from '../useCsvJourney';
import {ResultsView, EvidenceView} from '../QueryResultViews';
import {FeedbackPanel, ProgressSummary, SqlRevisionControl} from '../QueryTrustControls';
import {StitchSurface, StitchText} from './components';
import {stitchTokens} from './tokens';
import {ResultChart} from './ResultChart';
import {chartPoints, resultObservation} from './chart-data';

type AnalysisProps = ComponentProps<typeof QueryArtifactPanel> & {
  onAsk: (question: string, useModel?: boolean) => Promise<void>;
  workflow: ReactNode;
  suggestedQuestion: string;
};

const panelStyle = {
  border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)',
  background: 'var(--color-background-surface)', overflow: 'hidden',
} as const;

/** Presentation consumes authoritative session state; it never creates approval locally. */
export function StitchAnalysisWorkspace(props: AnalysisProps) {
  const {query, isExecuting, error, onRun, resultPage, resultError, onResultPageChange, onAsk} = props;
  const [question, setQuestion] = useState('');
  const provider = useAiProvider();
  const [useModel, setUseModel] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const [resultView, setResultView] = useState('bar');
  const [processingOpen, setProcessingOpen] = useState(!query.candidate);
  const compact = useMediaQuery('(max-width: 1023px)');
  const [fontSize, metrics] = stitchTokens.fontSize[compact ? 'headline-md-mobile' : 'headline-md'];
  const canApprove = query.session.state === 'awaiting_approval' && query.validation?.disposition === 'passed' && query.candidate != null;
  const succeeded = query.session.state === 'succeeded';
  const chartAvailable = succeeded && resultPage != null
    && resultPage.rows.length === resultPage.total_row_count
    && chartPoints(resultPage).length > 0;
  const observation = succeeded && query.result_summary ? resultObservation(resultPage, query.result_summary.is_truncated) : null;
  const showTable = !chartAvailable || resultView === 'table';
  const busy = isExecuting || props.isSubmittingRevision;
  const headline = succeeded ? observation ?? 'Your analysis is complete'
    : query.session.state === 'failed' ? 'This analysis could not finish'
    : query.session.state === 'abstained' ? 'The agent abstained'
    : query.session.state === 'blocked' ? 'The analysis was blocked'
    : query.session.state === 'needs_clarification' ? 'One detail needs clarification'
    : isExecuting ? 'Executing your approved query' : 'Review your generated SQL';
  const status = props.isSubmittingRevision ? 'Preparing your query…'
    : isExecuting ? 'Executing approved SQL…'
    : succeeded ? 'Query executed' : query.session.state.replaceAll('_', ' ');

  return <VStack role="main" gap={6} style={{padding: 'var(--stitch-space-24) var(--stitch-space-32)', minWidth: 0, width: '100%', maxWidth: 'var(--analysis-width)', minHeight: 'calc(100dvh - var(--stitch-space-56))', marginInline: 'auto'}}>
    <HStack gap={4} hAlign="between" vAlign="center" wrap="wrap">
      <HStack gap={2} vAlign="center" style={{...panelStyle, padding: 'var(--spacing-2) var(--spacing-4)', borderRadius: 'var(--radius-full)'}}><Icon icon={UserRound} size="sm" /><Text>{/^SQL Studio · [0-9a-f]{64}$/.test(query.question)?'Review this SQL Studio query':query.question}</Text></HStack>
      <Collapsible style={{width: 'auto', flexShrink: 0}} isOpen={processingOpen} onOpenChange={setProcessingOpen} trigger={<HStack gap={2} wrap="wrap"><Text type="supporting">{status}</Text>{props.progressEvents.length > 0 && <Text type="supporting">{props.progressEvents.length} recorded events</Text>}</HStack>}>
        {processingOpen && <VStack gap={3} style={{paddingBlock: 'var(--spacing-3)'}}>{props.workflow}<ProgressSummary events={props.progressEvents} isConnected={props.isProgressConnected} isExecuting={isExecuting} /></VStack>}
      </Collapsible>
    </HStack>
    <VStack gap={2} style={succeeded && !compact ? {minHeight: 'calc(var(--stitch-space-64) + var(--stitch-space-32))'} : undefined}>
      <Heading level={1} style={{fontSize, ...metrics, fontFamily: 'var(--font-family-heading)', margin: 0}}>{headline}</Heading>
      {query.result_summary && <StitchText>{query.result_summary.display_summary}</StitchText>}
      {provider && succeeded && query.result_summary && !query.result_summary.is_truncated
        && query.result_summary.row_count > 0 && query.result_summary.row_count <= 200
        && <AiInterpretation key={`${query.session.session_id}:${query.session.candidate_revision}`} query={query}/>}
      {query.resolved_question && <StitchText>{query.resolved_question}</StitchText>}
      {query.session.state === "needs_clarification" && <StitchText>{props.progressEvents.at(-1)?.displayMessage}</StitchText>}
      {provider === null && query.session.state === 'abstained' && <Banner status="info"
        title="Connect an AI provider to start analyzing your data."
        description={<a href="#settings">Open Settings → AI Providers</a>} />}
      {!query.candidate && query.session.state !== "needs_clarification" && <StitchText>The current question cannot be answered by the reviewed workflow; no SQL was produced or executed. Try the reviewed example or start a new analysis.</StitchText>}
      {props.isSubmittingRevision && <Text role="status">Preparing and validating the query. Existing results below belong to the previous completed request until preparation finishes.</Text>}
    </VStack>
    {error && <Banner status="error" title="The request could not be completed" description={error} />}
    <Grid columns={compact ? 1 : 11} gap={6}>
      <GridSpan columns={compact ? 1 : 5}>
        <StitchSurface style={{...panelStyle, minHeight: compact ? undefined : 'var(--analysis-panel-height)'}}>
          <HStack gap={2} wrap="wrap" vAlign="center" style={{padding: 'var(--spacing-4)', borderBottom: 'var(--stitch-border)'}}>
            <Heading level={2} style={{fontFamily: 'var(--font-family-body)', fontSize: 'var(--font-size-sm)'}}>Generated SQL</Heading>
            {query.validation?.disposition === 'passed' && <Text type="supporting">Deterministic validation passed</Text>}
          </HStack>
          <VStack gap={4} style={{padding: 'var(--spacing-4)', flex: 1}}>
            {query.candidate && <Button label="Open in SQL Studio" href="#sql-from-analysis" variant="ghost" size="sm" />}
            {query.candidate ? <CodeBlock container="section" hasLanguageLabel={false} language="sql" code={query.candidate.sql} hasLineNumbers hasCopyButton isWrapped width="100%" /> : <StitchText>No SQL was generated for this request.</StitchText>}
            {query.candidate && <SqlRevisionControl key={query.candidate.candidate_id} query={query} isSubmitting={props.isSubmittingRevision} onRevise={props.onReviseSql} />}
            {query.validation && (query.validation.disposition !== 'passed' || query.validation.warnings.length > 0) && <Banner status="warning" title="SQL validation details" description={query.validation.warnings.join(' ') || 'SQL validation did not pass. This candidate cannot be approved.'} />}
            {canApprove && <VStack gap={2}><Text weight="medium">Approval required for one bounded run</Text><StitchText token="label-md">Approval is bound to this exact SQL and context. Any edit invalidates it.</StitchText><Button label="Approve and run once" variant="primary" isDisabled={busy} isLoading={isExecuting} onClick={() => void onRun()} /></VStack>}
          </VStack>
          <HStack gap={3} wrap="wrap" style={{padding: 'var(--spacing-3) var(--spacing-4)', borderTop: 'var(--stitch-border)'}}><Text type="supporting">{query.candidate?.dialect ?? 'No dialect'}</Text><Text type="supporting">Candidate v{query.session.candidate_revision}</Text>{query.result_summary && <Text type="supporting">{query.result_summary.row_count} rows</Text>}</HStack>
        </StitchSurface>
      </GridSpan>
      <GridSpan columns={compact ? 1 : 6}>
        <StitchSurface style={{...panelStyle, minHeight: compact ? undefined : 'var(--analysis-panel-height)'}}>
          <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap" style={{padding: 'var(--spacing-3) var(--spacing-4)', borderBottom: 'var(--stitch-border)'}}>
            <Text weight="medium">{chartAvailable ? `${resultPage!.columns[1].replaceAll('_', ' ')} by ${resultPage!.columns[0]}` : 'Query results'}</Text>
            {chartAvailable && <SegmentedControl label="Result presentation" value={resultView} onChange={setResultView} size="sm"><SegmentedControlItem value="bar" label="Bar" /><SegmentedControlItem value="table" label="Table" /></SegmentedControl>}
          </HStack>
          <VStack gap={3} style={{padding: 'var(--spacing-4)'}}>
            {!showTable && <ResultChart page={resultPage} />}
            {showTable && succeeded && !resultPage && !resultError ? <Text role="status">Loading the returned rows…</Text> : showTable && <ResultsView query={query} page={resultPage} error={resultError} onPageChange={onResultPageChange} showSummary={!succeeded} />}
          </VStack>
        </StitchSurface>
      </GridSpan>
    </Grid>
    {succeeded&&<SaveInsight key={query.session.session_id} query={query} chart={{kind:chartAvailable&&resultView==="bar"?"bar":"table",category:0,measure:1,offset:resultPage?.offset??0}}/>}
    {query.result_summary && <StitchSurface padding={4} style={{background: 'var(--workspace-status-background)', border: 'var(--workspace-status-border)', borderRadius: 'var(--radius-container)'}}><VStack gap={2}><Text weight="medium">Executed within the approved bounds</Text><HStack gap={3} wrap="wrap"><Text type="supporting">{query.result_summary.is_truncated ? `Truncated at ${query.result_summary.row_count.toLocaleString()} returned rows` : 'Complete bounded result'}</Text>{resultPage && <Text type="supporting">Rows available in this process</Text>}</HStack><StitchText token="label-md">{observation ? 'The comparison uses every group returned by the approved SQL. Open the table to inspect the exact values.' : 'Open the result table to inspect the values returned by the approved SQL.'}</StitchText></VStack></StitchSurface>}
    <HStack gap={2} wrap="wrap" vAlign="center">
      {chartAvailable && <Button label="View raw results" variant="secondary" size="sm" onClick={() => setResultView('table')} />}
      {succeeded && resultPage && <Button label="Download safe CSV" variant="secondary" size="sm" icon={<Icon icon={Download} size="sm" />} href={reviewedQueryExportUrl(WORKSPACE_ID, query.session.session_id)} />}
    </HStack>
    <Collapsible trigger={<HStack gap={2} vAlign="center"><Icon icon={Database} size="sm" /><Text>Inspect data sources and validation</Text></HStack>} defaultIsOpen={false}><VStack gap={3}>
      {query.plan && <VStack gap={1}><Text weight="medium">Source tables</Text><Text>{query.plan.relation_names.join(', ')}</Text><Text type="supporting">Selected fields: {query.plan.selected_fields.join(', ')}</Text></VStack>}
      <EvidenceView query={query} />
    </VStack></Collapsible>
    {['succeeded', 'failed', 'blocked', 'abstained'].includes(query.session.state) && <Collapsible trigger="Review this analysis" defaultIsOpen={!succeeded}><FeedbackPanel feedback={props.feedback} isSubmitting={props.isSubmittingFeedback} onSubmit={props.onSubmitFeedback} /></Collapsible>}
    <VStack gap={3} style={{marginTop: 'auto', position: 'sticky', bottom: 0, background: 'var(--color-background-body)', paddingBlock: 'var(--spacing-3)'}}>
      <HStack gap={2} wrap="wrap"><Text type="supporting">New analysis:</Text><Button label={props.suggestedQuestion} size="sm" variant="secondary" isDisabled={busy} onClick={() => {setQuestion(props.suggestedQuestion); input.current?.focus();}} style={{borderRadius: 'var(--radius-full)', whiteSpace: 'normal', height: 'auto', padding: 'var(--spacing-2) var(--spacing-3)'}} /></HStack>
      <HStack gap={2} vAlign="center" style={{...panelStyle, borderRadius: 'var(--radius-full)', padding: 'var(--spacing-2) var(--spacing-3)', boxShadow: 'var(--stitch-shadow-inset)'}}>
        <TextArea ref={input} label="New question about this source" isLabelHidden value={question} onChange={setQuestion} placeholder="Ask a new question about your data…" rows={1} isDisabled={busy} width="100%" controlStyle={{border: 0, background: 'transparent', boxShadow: 'none'}} />
        <Button label="Ask" isIconOnly icon={<Icon icon={ArrowUp} size="sm" />} isLoading={props.isSubmittingRevision} isDisabled={!question.trim() || busy} onClick={() => void onAsk(question.trim(), Boolean(provider) && useModel)} style={{borderRadius: 'var(--radius-full)', flexShrink: 0}} />
      </HStack>
      {provider && <label><input type="checkbox" checked={useModel} disabled={busy} onChange={event=>setUseModel(event.target.checked)} /> Use {provider.provider} for questions beyond local tools. Share the question and approved schema.</label>}
      <StitchText token="label-sm">After an aggregate runs, ask “Now by” followed by another column to regroup the same measure. Each query requires approval.</StitchText>
    </VStack>
  </VStack>;
}
