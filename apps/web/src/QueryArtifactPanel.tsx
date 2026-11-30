import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {Card} from '@astryxdesign/core/Card';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {
  MetadataList,
  MetadataListItem,
} from '@astryxdesign/core/MetadataList';
import {Section} from '@astryxdesign/core/Section';
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Toolbar} from '@astryxdesign/core/Toolbar';
import {useMediaQuery} from '@astryxdesign/core/hooks';

import {
  CheckCircleIcon,
  CommandLineIcon,
  PlayIcon,
} from '@heroicons/react/24/outline';

import type {
  FeedbackRating,
  FeedbackSubmissionResponse,
  ProgressEvent,
  QueryResultPage,
  ReviewedQueryResponse,
} from './api';
import {EvidenceView, ResultsView} from './QueryResultViews';
import {
  FeedbackPanel,
  ProgressSummary,
  SqlRevisionControl,
} from './QueryTrustControls';

export type ArtifactView = 'sql' | 'results' | 'evidence';

export function QueryArtifactPanel({
  query,
  view,
  onViewChange,
  onRun,
  isCompact,
  isExecuting,
  error,
  resultPage,
  resultError,
  onResultPageChange,
  progressEvents,
  isProgressConnected,
  feedback,
  isSubmittingFeedback,
  onReviseSql,
  onSubmitFeedback,
  isSubmittingRevision,
}: {
  query: ReviewedQueryResponse;
  view: ArtifactView;
  onViewChange: (view: ArtifactView) => void;
  onRun: () => Promise<void>;
  isCompact: boolean;
  isExecuting: boolean;
  error: string | null;
  resultPage: QueryResultPage | null;
  resultError: string | null;
  onResultPageChange: (page: number) => Promise<void>;
  progressEvents: ProgressEvent[];
  isProgressConnected: boolean;
  feedback: FeedbackSubmissionResponse | null;
  isSubmittingFeedback: boolean;
  onReviseSql: (sql: string) => Promise<void>;
  onSubmitFeedback: (
    rating: FeedbackRating,
    correction?: {correctedMeaning?: string; correctedSql?: string},
  ) => Promise<void>;
  isSubmittingRevision: boolean;
}) {
  const candidate = query.candidate;
  const plan = query.plan;
  const validation = query.validation;
  const hasExecuted = query.session.state === 'succeeded';
  const hasFailed = query.session.state === 'failed';
  const hasApproval = query.approval?.status === 'granted';
  const isTerminal = ['succeeded', 'failed', 'blocked', 'abstained'].includes(
    query.session.state,
  );
  const isJoinedQuery = (plan?.relationship_ids.length ?? 0) > 0;
  const isNarrow = useMediaQuery('(max-width: 479px)');
  const metadataColumns = isNarrow ? 1 : isCompact ? 2 : 4;
  const artifactControl = (
    <SegmentedControl
      label="Artifact view"
      value={view}
      onChange={(value) => onViewChange(value as ArtifactView)}
      size="sm">
      <SegmentedControlItem value="sql" label="SQL" />
      <SegmentedControlItem value="results" label="Results" />
      <SegmentedControlItem value="evidence" label="Evidence" />
    </SegmentedControl>
  );
  const artifactHeading = (
    <HStack gap={2} vAlign="center">
      <Icon icon={CommandLineIcon} size="sm" color="secondary" />
      <VStack gap={0}>
        <Text type="label" weight="semibold">
          {isJoinedQuery ? 'Revenue by customer segment' : 'Revenue by region'}
        </Text>
        <Text type="supporting" color="secondary">Validated reviewed query · DuckDB</Text>
      </VStack>
    </HStack>
  );

  if (candidate == null || plan == null || validation == null) {
    const emptyState = emptyCandidateMessage(query);
    return (
      <Section variant="transparent" padding={5}>
        <VStack gap={4}>
          <Banner
            status="warning"
            title={emptyState.title}
            description={emptyState.description}
          />
          {isTerminal && (
            <FeedbackPanel
              feedback={feedback}
              isSubmitting={isSubmittingFeedback}
              onSubmit={onSubmitFeedback}
            />
          )}
        </VStack>
      </Section>
    );
  }

  return (
    <Card variant="transparent" height="100%" padding={0}>
      <VStack height="100%">
        {isCompact ? (
          <Section variant="transparent" padding={3} dividers={['bottom']}>
            <VStack gap={3}>{artifactHeading}{artifactControl}</VStack>
          </Section>
        ) : (
          <Toolbar
            label="Query review controls"
            dividers={['bottom']}
            startContent={artifactHeading}
            centerContent={artifactControl}
          />
        )}
        <StackItem size="fill" isScrollable>
          <Section variant="transparent" padding={isCompact ? 3 : 5}>
            <VStack gap={4}>
              <ProgressSummary
                events={progressEvents}
                isConnected={isProgressConnected}
                isExecuting={isExecuting}
              />
              {error != null && (
                <Banner
                  status="error"
                  title="The request could not be completed"
                  description={error}
                />
              )}
              {view === 'sql' && (
                <VStack gap={4}>
                  <Section variant="muted" padding={3}>
                    <HStack gap={2} vAlign="center">
                      <Icon icon={CheckCircleIcon} size="md" color="success" />
                      <StackItem size="fill">
                        <VStack gap={0}>
                          <Text type="label" weight="semibold">Deterministic validation passed</Text>
                          <Text type="supporting" color="secondary">
                            Server-owned reviewed SQL, catalog-grounded plan, read-only role and bounded explain passed.
                          </Text>
                        </VStack>
                      </StackItem>
                    </HStack>
                  </Section>
                  <VStack gap={2}>
                    <Heading level={2}>Query plan</Heading>
                    <MetadataList columns={metadataColumns} label={{position: 'top'}}>
                      <MetadataListItem label="Relations">{plan.relation_names.join(', ')}</MetadataListItem>
                      <MetadataListItem label="Relationships">
                        {plan.relationship_ids.length === 0
                          ? 'None'
                          : plan.relationship_ids.join(', ')}
                      </MetadataListItem>
                      <MetadataListItem label="Selected fields">{plan.selected_fields.join(', ')}</MetadataListItem>
                      <MetadataListItem label="Assumptions">
                        {plan.unresolved_assumptions.length === 0 ? 'None' : plan.unresolved_assumptions.join(', ')}
                      </MetadataListItem>
                    </MetadataList>
                  </VStack>
                  <CodeBlock
                    title={
                      isJoinedQuery
                        ? 'reviewed_revenue_by_customer_segment.sql'
                        : 'reviewed_revenue_by_region.sql'
                    }
                    language="sql"
                    code={candidate.sql}
                    hasCopyButton
                    hasLineNumbers
                  />
                  <SqlRevisionControl
                    key={candidate.candidate_id}
                    query={query}
                    isSubmitting={isSubmittingRevision}
                    onRevise={onReviseSql}
                  />
                  <Banner
                    status={hasFailed ? 'error' : hasExecuted ? 'success' : 'info'}
                    title={
                      hasFailed
                        ? 'Execution failed safely'
                        : hasExecuted
                          ? 'Approval consumed'
                          : hasApproval
                            ? 'Approval granted for one bounded run'
                            : 'Approval required for one bounded run'
                    }
                    description={
                      hasFailed
                        ? 'The attempt is terminal and its approval cannot be replayed. Prepare a new Query Session before trying again.'
                        : hasExecuted
                        ? 'This approval cannot be replayed. Prepare a new Query Session to run again.'
                        : hasApproval
                          ? 'The server has bound approval to this exact SQL and context. It is ready for one execution attempt.'
                          : 'Approval is bound to this exact SQL and context. Any edit would invalidate it.'
                    }
                    collapsible={false}
                    endContent={
                      <Button
                        label={
                          hasFailed
                            ? 'Execution failed'
                            : hasExecuted
                              ? 'Executed once'
                              : hasApproval
                                ? 'Run approved query once'
                                : 'Approve and run once'
                        }
                        variant="primary"
                        size="sm"
                        icon={<Icon icon={PlayIcon} size="sm" />}
                        isDisabled={hasExecuted || hasFailed}
                        isLoading={isExecuting}
                        onClick={onRun}
                      />
                    }>
                    <MetadataList columns={metadataColumns} label={{position: 'top'}}>
                      <MetadataListItem label="SQL fingerprint">{shortFingerprint(candidate.fingerprint)}</MetadataListItem>
                      <MetadataListItem label="Source">CSV / DuckDB</MetadataListItem>
                      <MetadataListItem label="Catalog">{candidate.catalog_version}</MetadataListItem>
                      <MetadataListItem label="Execution bounds">10s · 1,000 rows</MetadataListItem>
                    </MetadataList>
                  </Banner>
                </VStack>
              )}
              {view === 'results' && (
                <ResultsView
                  query={query}
                  page={resultPage}
                  error={resultError}
                  onPageChange={onResultPageChange}
                />
              )}
              {view === 'evidence' && <EvidenceView query={query} />}
              {isTerminal && (
                <FeedbackPanel
                  feedback={feedback}
                  isSubmitting={isSubmittingFeedback}
                  onSubmit={onSubmitFeedback}
                />
              )}
            </VStack>
          </Section>
        </StackItem>
      </VStack>
    </Card>
  );
}

function shortFingerprint(fingerprint: string): string {
  return fingerprint.length <= 12
    ? fingerprint
    : `${fingerprint.slice(0, 6)}…${fingerprint.slice(-6)}`;
}

function emptyCandidateMessage(query: ReviewedQueryResponse): {
  title: string;
  description: string;
} {
  switch (query.session.state) {
    case 'needs_clarification':
      return {
        title: 'Clarification is required',
        description:
          'The question is ambiguous enough to change the result. No SQL was produced or executed.',
      };
    case 'blocked':
      return {
        title: 'The analysis was blocked',
        description:
          'The current catalog or policy cannot support a safe candidate. No SQL was executed.',
      };
    case 'abstained':
      return {
        title: 'The agent abstained',
        description:
          'This question is not covered by the reviewed workflow, so no SQL was produced or executed.',
      };
    default:
      return {
        title: 'No validated SQL is available',
        description:
          'The workflow did not produce a candidate that can be approved or executed.',
      };
  }
}
