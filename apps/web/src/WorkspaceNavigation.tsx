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
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';

import {LockClosedIcon, ShieldCheckIcon} from '@heroicons/react/24/outline';

export type WorkspaceView = 'conversation' | 'review';

export function ProductNav() {
  return (
    <SideNav
      header={
        <SideNavHeading
          heading="QueryProof"
          superheading="Text-to-SQL workbench"
          subheading="Local CSV workspace"
          icon={<Icon icon={ShieldCheckIcon} size="md" />}
        />
      }
      collapsible={{defaultIsCollapsed: false}}
      footer={
        <Section variant="muted" padding={3}>
          <VStack gap={1}>
            <HStack gap={2} vAlign="center">
              <Icon icon={LockClosedIcon} size="sm" color="success" />
              <Text type="label" weight="semibold">Read-only gateway</Text>
            </HStack>
            <Text type="supporting" color="secondary">DuckDB · 10s timeout</Text>
          </VStack>
        </Section>
      }>
      <SideNavSection title="Workspace">
        <SideNavItem label="Ask data" href="#ask" isSelected />
        <SideNavItem label="Query history" href="#history" />
        <SideNavItem label="Verified queries" href="#verified" endContent="1" />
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

export function WorkflowSummary({
  activeStep,
  isCompact,
  workspaceView,
  onWorkspaceViewChange,
  hasQuery,
}: {
  activeStep: number;
  isCompact: boolean;
  workspaceView: WorkspaceView;
  onWorkspaceViewChange: (view: WorkspaceView) => void;
  hasQuery: boolean;
}) {
  return (
    <Section variant="transparent" padding={isCompact ? 3 : 4} dividers={['bottom']}>
      <VStack gap={3}>
        <HStack gap={3} vAlign="center" wrap="wrap">
          <StackItem size="fill">
            <VStack gap={0}>
              <Heading level={1}>Ask your data</Heading>
              <Text color="secondary">
                Review the evidence and execution bounds before anything runs.
              </Text>
            </VStack>
          </StackItem>
          <HStack gap={2} wrap="wrap">
            <Token label="CSV" />
            <Token label="DuckDB" />
            <Token label="Reviewed query v1" />
          </HStack>
        </HStack>
        <Stepper
          activeStep={activeStep}
          density="compact"
          indicatorPosition="on-track"
          label="Query workflow"
          horizontalOptions={{minimumStepWidth: 112, collapsedVariant: 'withLabel'}}>
          <Step step={0} label="Understand" />
          <Step step={1} label="Retrieve" />
          <Step step={2} label="Plan" />
          <Step step={3} label="Validate" />
          <Step step={4} label="Explain" />
          <Step step={5} label="Await approval" />
          <Step step={6} label="Execute" status={activeStep === 6 ? 'success' : undefined} />
        </Stepper>
        {isCompact && hasQuery && (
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
