import {useState} from 'react';

import {AppShell} from '@astryxdesign/core/AppShell';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Card} from '@astryxdesign/core/Card';
import {
  ChatComposer,
  ChatComposerInput,
  ChatLayout,
  ChatMessage,
  ChatMessageBubble,
  ChatMessageList,
  ChatSystemMessage,
  ChatToolCalls,
} from '@astryxdesign/core/Chat';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Divider} from '@astryxdesign/core/Divider';
import {Grid} from '@astryxdesign/core/Grid';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Markdown} from '@astryxdesign/core/Markdown';
import {Section} from '@astryxdesign/core/Section';
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl';
import {
  SideNav,
  SideNavHeading,
  SideNavItem,
  SideNavSection,
} from '@astryxdesign/core/SideNav';
import {Step, Stepper} from '@astryxdesign/core/Stepper';
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@astryxdesign/core/Table';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';
import {Toolbar} from '@astryxdesign/core/Toolbar';
import {TopNav, TopNavHeading} from '@astryxdesign/core/TopNav';

import {
  ArrowPathIcon,
  BoltIcon,
  CheckCircleIcon,
  CommandLineIcon,
  LockClosedIcon,
  PlayIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';

const SQL = `WITH active_accounts AS (
  SELECT COUNT(DISTINCT s.customer_id) AS total
  FROM subscriptions AS s
  JOIN customers AS c ON c.id = s.customer_id
  WHERE c.country = :country
    AND s.is_trial = FALSE
    AND s.status = 'active'
),
cancelled_accounts AS (
  SELECT COUNT(DISTINCT s.customer_id) AS total
  FROM subscriptions AS s
  JOIN customers AS c ON c.id = s.customer_id
  WHERE c.country = :country
    AND s.is_trial = FALSE
    AND s.cancelled_at >= :quarter_start
    AND s.cancelled_at < :quarter_end
)
SELECT
  cancelled_accounts.total,
  active_accounts.total AS active_accounts,
  ROUND(
    cancelled_accounts.total::numeric /
    NULLIF(active_accounts.total, 0) * 100,
    2
  ) AS churn_rate
FROM active_accounts
CROSS JOIN cancelled_accounts;`;

type ArtifactView = 'sql' | 'results' | 'evidence';

function ProductNav() {
  return (
    <SideNav
      header={
        <SideNavHeading
          heading="QueryProof"
          superheading="AI data agent"
          subheading="SaaS analytics"
          icon={<Icon icon={ShieldCheckIcon} size="md" />}
        />
      }
      collapsible={{defaultIsCollapsed: false}}
      footer={
        <Section variant="muted" padding={3}>
          <VStack gap={1}>
            <HStack gap={2} vAlign="center">
              <Icon icon={LockClosedIcon} size="sm" color="success" />
              <Text type="label" weight="semibold">
                Read-only gateway
              </Text>
            </HStack>
            <Text type="supporting" color="secondary">
              PostgreSQL · 10s timeout
            </Text>
          </VStack>
        </Section>
      }>
      <SideNavSection title="Workspace">
        <SideNavItem label="Ask data" href="#ask" isSelected />
        <SideNavItem label="Query history" href="#history" endContent="24" />
        <SideNavItem label="Verified queries" href="#verified" endContent="18" />
      </SideNavSection>
      <SideNavSection title="Knowledge">
        <SideNavItem label="Semantic layer" href="#semantic" />
        <SideNavItem label="Schema explorer" href="#schema" />
        <SideNavItem label="Evaluation suite" href="#evaluation" />
      </SideNavSection>
      <SideNavSection title="Admin">
        <SideNavItem label="Connections" href="#connections" />
        <SideNavItem label="Policies" href="#policies" />
      </SideNavSection>
    </SideNav>
  );
}

function WorkflowSummary({activeStep}: {activeStep: number}) {
  return (
    <Section variant="transparent" padding={4} dividers={['bottom']}>
      <VStack gap={3}>
        <HStack gap={3} vAlign="center" wrap="wrap">
          <StackItem size="fill">
            <VStack gap={0}>
              <Heading level={1}>Ask your data</Heading>
              <Text color="secondary">
                Strands coordinates retrieval, validation and safe execution.
              </Text>
            </VStack>
          </StackItem>
          <Badge label="PostgreSQL" variant="purple" />
          <Badge label="Semantic v12" variant="teal" />
        </HStack>
        <Stepper
          activeStep={activeStep}
          density="compact"
          indicatorPosition="on-track"
          label="Query workflow"
          horizontalOptions={{
            minimumStepWidth: 112,
            collapsedVariant: 'withLabel',
          }}>
          <Step step={0} label="Understand" />
          <Step step={1} label="Retrieve" />
          <Step step={2} label="Plan" />
          <Step step={3} label="Validate" />
          <Step step={4} label="Explain" />
          <Step step={5} label="Execute" status="success" />
        </Stepper>
      </VStack>
    </Section>
  );
}

function Conversation() {
  return (
    <ChatLayout
      density="compact"
      composer={
        <ChatComposer
          placeholder="Ask a question about your data…"
          onSubmit={() => {}}
          input={<ChatComposerInput />}
          footerActions={
            <Text type="supporting" color="secondary">
              Read-only · SQL is validated before execution
            </Text>
          }
        />
      }>
      <ChatMessageList>
        <ChatSystemMessage variant="divider">Current analysis</ChatSystemMessage>
        <ChatMessage sender="user">
          <ChatMessageBubble>
            What was the churn rate for French customers last quarter?
          </ChatMessageBubble>
        </ChatMessage>

        <ChatMessage sender="assistant" avatar={<Avatar name="QueryProof" size="md" />}>
          <ChatToolCalls
            defaultIsExpanded
            calls={[
              {
                name: 'analyze_intent',
                target: 'churn rate · France · previous quarter',
                status: 'complete',
                duration: '182ms',
              },
              {
                name: 'retrieve_context',
                target: 'semantic layer + schema + verified SQL',
                status: 'complete',
                duration: '324ms',
              },
              {
                name: 'validate_sql',
                target: 'AST policy + permissions + cost',
                status: 'complete',
                duration: '96ms',
              },
            ]}
          />
          <ChatMessageBubble variant="ghost">
            <Markdown density="compact">{`I found an approved definition for **customer churn** and generated a query using the verified customer-to-subscription join.

**Interpretation**
- Grain: distinct paid customer accounts
- Period: July 1–September 30, 2026
- Exclusion: trial subscriptions
- Geography: billing country = France

The query passed the read-only policy and the estimated scan is below the workspace limit.`}</Markdown>
          </ChatMessageBubble>
        </ChatMessage>

        <ChatSystemMessage>
          SQL ready for review · no unresolved assumptions
        </ChatSystemMessage>
      </ChatMessageList>
    </ChatLayout>
  );
}

function MetricCard({label, value, note}: {label: string; value: string; note: string}) {
  return (
    <Card variant="muted" padding={3}>
      <VStack gap={1}>
        <Text type="supporting" color="secondary">
          {label}
        </Text>
        <Heading level={3}>{value}</Heading>
        <Text type="supporting">{note}</Text>
      </VStack>
    </Card>
  );
}

function ResultsView() {
  return (
    <VStack gap={4}>
      <Grid columns={{minWidth: 180, max: 3}} gap={3}>
        <MetricCard label="Churn rate" value="4.82%" note="Previous quarter" />
        <MetricCard label="Cancelled" value="184" note="Paid accounts" />
        <MetricCard label="Active base" value="3,817" note="French customers" />
      </Grid>
      <Section variant="transparent" padding={0}>
        <VStack gap={2}>
          <Heading level={3}>Quarter comparison</Heading>
          <Table density="compact" dividers="grid">
            <TableHeader>
              <TableRow>
                <TableHeaderCell>Quarter</TableHeaderCell>
                <TableHeaderCell>Active accounts</TableHeaderCell>
                <TableHeaderCell>Cancelled</TableHeaderCell>
                <TableHeaderCell>Churn rate</TableHeaderCell>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>Q3 2026</TableCell>
                <TableCell>3,817</TableCell>
                <TableCell>184</TableCell>
                <TableCell>4.82%</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Q2 2026</TableCell>
                <TableCell>3,692</TableCell>
                <TableCell>165</TableCell>
                <TableCell>4.47%</TableCell>
              </TableRow>
              <TableRow>
                <TableCell>Q1 2026</TableCell>
                <TableCell>3,541</TableCell>
                <TableCell>151</TableCell>
                <TableCell>4.26%</TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </VStack>
      </Section>
    </VStack>
  );
}

function EvidenceView() {
  return (
    <VStack gap={4}>
      <Section variant="muted" padding={4}>
        <VStack gap={3}>
          <HStack gap={2} vAlign="center">
            <Icon icon={CheckCircleIcon} size="md" color="success" />
            <Heading level={3}>High confidence · 94%</Heading>
          </HStack>
          <Text>
            An approved metric, join path and verified example all matched this question.
          </Text>
        </VStack>
      </Section>

      <VStack gap={3}>
        <Heading level={3}>Semantic evidence</Heading>
        <HStack gap={2} wrap="wrap">
          <Token label="metric: customer_churn_rate" />
          <Token label="entity: paid_customer" />
          <Token label="rule: exclude_trials" />
          <Token label="join: customers → subscriptions" />
        </HStack>
        <Text color="secondary">
          Customer churn is defined as distinct paid accounts cancelled during the period divided by the active paid account base. The Finance Analytics team approved this definition on November 12, 2026.
        </Text>
      </VStack>

      <Divider />

      <VStack gap={3}>
        <Heading level={3}>Safety report</Heading>
        <Grid columns={{minWidth: 200, max: 2}} gap={3}>
          <Card padding={3}>
            <VStack gap={1}>
              <HStack gap={2} vAlign="center">
                <Icon icon={ShieldCheckIcon} size="sm" color="success" />
                <Text type="label" weight="semibold">Policy passed</Text>
              </HStack>
              <Text type="supporting" color="secondary">
                Single read-only statement; all objects authorized.
              </Text>
            </VStack>
          </Card>
          <Card padding={3}>
            <VStack gap={1}>
              <HStack gap={2} vAlign="center">
                <Icon icon={BoltIcon} size="sm" color="success" />
                <Text type="label" weight="semibold">Cost passed</Text>
              </HStack>
              <Text type="supporting" color="secondary">
                Estimated 48k rows scanned in 640ms.
              </Text>
            </VStack>
          </Card>
        </Grid>
      </VStack>
    </VStack>
  );
}

function ArtifactPanel({
  view,
  onViewChange,
  onRun,
}: {
  view: ArtifactView;
  onViewChange: (view: ArtifactView) => void;
  onRun: () => void;
}) {
  return (
    <Card variant="transparent" height="100%" padding={0}>
      <VStack height="100%">
        <Toolbar
          label="Query review controls"
          dividers={['bottom']}
          startContent={
            <HStack gap={2} vAlign="center">
              <Icon icon={CommandLineIcon} size="sm" color="secondary" />
              <VStack gap={0}>
                <Text type="label" weight="semibold">Churn analysis</Text>
                <Text type="supporting" color="secondary">Draft query · PostgreSQL</Text>
              </VStack>
            </HStack>
          }
          centerContent={
            <SegmentedControl
              label="Artifact view"
              value={view}
              onChange={(value) => onViewChange(value as ArtifactView)}
              size="sm">
              <SegmentedControlItem value="sql" label="SQL" />
              <SegmentedControlItem value="results" label="Results" />
              <SegmentedControlItem value="evidence" label="Evidence" />
            </SegmentedControl>
          }
          endContent={
            <Button
              label="Run validated query"
              variant="primary"
              size="sm"
              icon={<Icon icon={PlayIcon} size="sm" />}
              onClick={onRun}
            />
          }
        />

        <StackItem size="fill" isScrollable>
          <Section variant="transparent" padding={5}>
            {view === 'sql' && (
              <VStack gap={4}>
                <Grid columns={{minWidth: 180, max: 3}} gap={3}>
                  <MetricCard label="Policy" value="Passed" note="Read-only AST" />
                  <MetricCard label="Estimated cost" value="Low" note="48k rows" />
                  <MetricCard label="Confidence" value="94%" note="No ambiguity" />
                </Grid>
                <CodeBlock
                  title="generated_query.sql"
                  language="sql"
                  code={SQL}
                  hasCopyButton
                  hasLineNumbers
                />
                <Section variant="muted" padding={3}>
                  <HStack gap={2} vAlign="center">
                    <Icon icon={LockClosedIcon} size="sm" color="success" />
                    <Text type="supporting">
                      Parameters are bound by the database gateway. The model cannot alter execution limits.
                    </Text>
                  </HStack>
                </Section>
              </VStack>
            )}
            {view === 'results' && <ResultsView />}
            {view === 'evidence' && <EvidenceView />}
          </Section>
        </StackItem>
      </VStack>
    </Card>
  );
}

export default function App() {
  const [view, setView] = useState<ArtifactView>('sql');
  const [activeStep, setActiveStep] = useState(4);

  const runQuery = () => {
    setActiveStep(5);
    setView('results');
  };

  const resetQuery = () => {
    setActiveStep(4);
    setView('sql');
  };

  return (
    <AppShell
      height="fill"
      variant="section"
      contentPadding={0}
      sideNav={<ProductNav />}
      topNav={
        <TopNav
          label="Product navigation"
          heading={
            <TopNavHeading
              heading="Trust-first workspace"
              logo={<Icon icon={SparklesIcon} size="md" />}
            />
          }
          endContent={
            <HStack gap={2} vAlign="center">
              <Button
                label="Reset analysis"
                variant="ghost"
                size="sm"
                icon={<Icon icon={ArrowPathIcon} size="sm" />}
                onClick={resetQuery}
              />
              <Avatar name="Hicham Rkiba" size="sm" />
            </HStack>
          }
        />
      }>
      <VStack height="100%">
        <WorkflowSummary activeStep={activeStep} />
        <StackItem size="fill">
          <HStack height="100%">
            <Section
              variant="transparent"
              width="42%"
              height="100%"
              padding={0}
              dividers={['end']}>
              <Conversation />
            </Section>
            <StackItem size="fill">
              <ArtifactPanel
                view={view}
                onViewChange={setView}
                onRun={runQuery}
              />
            </StackItem>
          </HStack>
        </StackItem>
      </VStack>
    </AppShell>
  );
}
