import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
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
import type {StepStatus} from '@astryxdesign/core/Stepper';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';

import {
  Cog6ToothIcon,
  BookmarkIcon,
  CodeBracketIcon,
  ClockIcon,
  TableCellsIcon,
  CircleStackIcon,
  HomeIcon,
  LockClosedIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';

export type WorkspaceView = 'conversation' | 'review';

export function ProductNav({route}: {route: string}) {
  return (
    <SideNav
      header={
        <SideNavHeading
          heading="Text-to-SQL"
          superheading="QueryProof"
          subheading="Trust-first workspace"
          icon={<Icon icon={ShieldCheckIcon} size="md" />}
        />
      }
      collapsible={{defaultIsCollapsed: false}}
      footer={
        <Section variant="transparent" padding={3} dividers={['top']}>
          <VStack gap={1}>
            <HStack gap={2} vAlign="center">
              <Icon icon={LockClosedIcon} size="sm" color="success" />
              <Text type="supporting" weight="semibold">Read-only execution</Text>
            </HStack>
            <Text type="supporting" color="secondary">DuckDB · Bounded execution</Text>
          </VStack>
        </Section>
      }>
      <SideNavSection title="Workspace">
        <SideNavItem
          label="New analysis"
          href="#ask"
          icon={SparklesIcon}
          isSelected={route !== '#sources'}
        />
        <SideNavItem
          label="Data source"
          href="#sources"
          icon={CircleStackIcon}
          isSelected={route === '#sources'}
        />
        <SideNavItem label="Schema explorer" href="#schema" icon={TableCellsIcon} />
        <SideNavItem label="SQL Studio" href="#sql" icon={CodeBracketIcon} />
        <SideNavItem label="Query history" href="#history" icon={ClockIcon} />
        <SideNavItem label="Saved insights" href="#insights" icon={BookmarkIcon} />
      </SideNavSection>
      <SideNavSection title="QueryProof">
        <SideNavItem label="Settings" href="#settings" icon={Cog6ToothIcon} />
        <SideNavItem label="Product overview" href="#home" icon={HomeIcon} />
      </SideNavSection>
    </SideNav>
  );
}

export function WorkflowSummary({
  activeStep,
  activeStatus,
  isCompact,
  workspaceView,
  onWorkspaceViewChange,
  hasQuery,
  candidateRevision,
}: {
  activeStep: number;
  activeStatus: StepStatus | undefined;
  isCompact: boolean;
  workspaceView: WorkspaceView;
  onWorkspaceViewChange: (view: WorkspaceView) => void;
  hasQuery: boolean;
  candidateRevision: number | null;
}) {
  if (!hasQuery) return null;

  return (
    <Section
      variant="transparent"
      padding={3}
      dividers={['bottom']}>
      <VStack gap={3}>
        <HStack gap={3} vAlign="center" wrap="wrap">
          <StackItem size="fill">
            <VStack gap={0}>
              <Heading level={1}>Analysis review</Heading>
              <Text type="supporting" color="secondary">
                Understand → retrieve → plan → validate → explain → approve → execute
              </Text>
            </VStack>
          </StackItem>
          <HStack gap={2} wrap="wrap">
            <Token label="CSV · DuckDB" />
            <Token
              label={
                candidateRevision == null
                  ? 'Reviewed workflow'
                  : `Candidate v${candidateRevision}`
              }
            />
          </HStack>
        </HStack>
        <Stepper
          activeStep={activeStep}
          density="compact"
          indicatorPosition="on-track"
          label="Query workflow"
          horizontalOptions={{minimumStepWidth: 112, collapsedVariant: 'withLabel'}}>
          <Step step={0} label="Understand" status={activeStep === 0 ? activeStatus : undefined} />
          <Step step={1} label="Retrieve" status={activeStep === 1 ? activeStatus : undefined} />
          <Step step={2} label="Plan" status={activeStep === 2 ? activeStatus : undefined} />
          <Step step={3} label="Validate" status={activeStep === 3 ? activeStatus : undefined} />
          <Step step={4} label="Explain" status={activeStep === 4 ? activeStatus : undefined} />
          <Step step={5} label="Await approval" status={activeStep === 5 ? activeStatus : undefined} />
          <Step step={6} label="Execute" status={activeStep === 6 ? activeStatus : undefined} />
        </Stepper>
        {isCompact && (
          <SegmentedControl
            label="Workspace panel"
            value={workspaceView}
            onChange={(value) => onWorkspaceViewChange(value as WorkspaceView)}
            size="sm"
            layout="fill">
            <SegmentedControlItem value="conversation" label="Conversation" />
            <SegmentedControlItem value="review" label="Query review" />
          </SegmentedControl>
        )}
      </VStack>
    </Section>
  );
}
