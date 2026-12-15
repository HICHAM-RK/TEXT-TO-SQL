import {useState, type ReactNode} from 'react';

import {Button} from '@astryxdesign/core/Button';
import {Card} from '@astryxdesign/core/Card';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Grid} from '@astryxdesign/core/Grid';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Section} from '@astryxdesign/core/Section';
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl';
import {Heading, Text} from '@astryxdesign/core/Text';
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@astryxdesign/core/Table';
import {Token} from '@astryxdesign/core/Token';
import {TopNav, TopNavHeading, TopNavItem} from '@astryxdesign/core/TopNav';
import {useMediaQuery} from '@astryxdesign/core/hooks';

import {
  ArrowRightIcon,
  ArrowTrendingUpIcon,
  ChartBarIcon,
  ChatBubbleLeftRightIcon,
  CircleStackIcon,
  CodeBracketIcon,
  MagnifyingGlassIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from '@heroicons/react/24/outline';

type DemoView = 'answer' | 'sql' | 'results';

export function LandingPage() {
  const isPhone = useMediaQuery('(max-width: 639px)');
  const isStacked = useMediaQuery('(max-width: 1023px)');
  const isHeroStacked = useMediaQuery('(max-width: 1199px)');
  const [demoView, setDemoView] = useState<DemoView>('answer');

  return (
    <VStack gap={0}>
      <Section id="ask" variant="atmosphere" padding={0}>
        <TopNav
          label="Website navigation"
          style={{background: 'transparent', maxWidth: 'var(--landing-content)', marginInline: 'auto'}}
          heading={
            <TopNavHeading
              heading="Text-to-SQL"
              logo={<Icon icon={ArrowTrendingUpIcon} size="md" />}
            />
          }
          centerContent={isPhone ? undefined : (
            <HStack gap={2}>
              <TopNavItem label="Product" href="#product" />
              <TopNavItem label="How it works" href="#how-it-works" />
              <TopNavItem
                label="GitHub"
                href="https://github.com/HICHAM-RK/TEXT-TO-SQL"
                target="_blank"
                rel="noreferrer"
              />
            </HStack>
          )}
          endContent={
            <Button
              label={isPhone ? 'Start' : 'Get started'}
              href="#ask"
              variant="primary"
              size="sm"
              icon={<Icon icon={ArrowRightIcon} size="sm" />}
            />
          }
        />

        <Section variant="transparent" padding={isPhone ? 4 : 1}>
          <VStack
            gap={isPhone ? 3 : 0}
            hAlign="center"
            width="100%"
            maxWidth="var(--landing-content)"
            style={{marginInline: 'auto'}}>
            {isHeroStacked ? (
              <HeroCopy isPhone={isPhone} />
            ) : (
              <HStack gap={6} width="100%" vAlign="center">
                <StackItem size="static"><MetricCard /></StackItem>
                <StackItem size="fill"><HeroCopy isPhone={false} /></StackItem>
                <StackItem size="static"><SourceCard /></StackItem>
              </HStack>
            )}
            <ProductWindow isPhone={isPhone} isStacked={isStacked} />
          </VStack>
        </Section>
      </Section>

      <Section id="product" variant="transparent" padding={isPhone ? 5 : 6}>
        <VStack gap={6} width="100%" maxWidth="var(--landing-content)" style={{marginInline: 'auto'}}>
          <VStack
            gap={2}
            hAlign="center"
            maxWidth="var(--landing-copy)"
            style={{marginInline: 'auto'}}>
            <Heading level={2} type="display-3" justify="center">
              A trust-first analyst for your CSV data.
            </Heading>
            <Text color="secondary" justify="center">
              Turn natural-language questions into reviewed SQL, bounded results,
              and business answers grounded in your approved data.
            </Text>
          </VStack>
          <HStack gap={3} hAlign="center" wrap="wrap">
            <Text type="supporting" color="secondary">Current data source</Text>
            <Token label="CSV" />
            <Token label="DuckDB" />
            <Token label="Read-only execution" />
            <Token label="Explicit approval" />
          </HStack>
          <CapabilityCards isStacked={isStacked} />
        </VStack>
      </Section>

      <Section variant="transparent" padding={isPhone ? 5 : 6}>
        <DemoSection
          isStacked={isStacked}
          demoView={demoView}
          onDemoViewChange={setDemoView}
        />
      </Section>

      <Section id="how-it-works" variant="transparent" padding={isPhone ? 5 : 6}>
        <HowItWorks isStacked={isStacked} />
      </Section>

      <Section id="trust" variant="transparent" padding={isPhone ? 5 : 6}>
        <TrustSection isStacked={isStacked} />
      </Section>

      <Section variant="transparent" padding={isPhone ? 3 : 6}>
        <VStack width="100%" maxWidth="var(--landing-content)" gap={4} style={{marginInline: 'auto'}}>
          <Section variant="atmosphere" padding={isPhone ? 5 : 8}>
            <VStack gap={3} hAlign="center">
              <Heading level={2} type="display-3" justify="center">
                Turn your data into answers.
              </Heading>
              <Text color="secondary" justify="center">
                Start with a CSV, review the generated SQL, and approve one bounded run.
              </Text>
              <HStack gap={2} wrap="wrap" hAlign="center">
                <Button
                  label="Start exploring"
                  href="#ask"
                  variant="primary"
                  icon={<Icon icon={ArrowRightIcon} size="sm" />}
                />
                <Button label="View the workflow" href="#how-it-works" variant="ghost" />
              </HStack>
            </VStack>
          </Section>
          <Footer isStacked={isStacked} />
        </VStack>
      </Section>
    </VStack>
  );
}

function HeroCopy({isPhone}: {isPhone: boolean}) {
  return (
    <VStack gap={0} hAlign="center" maxWidth="var(--landing-copy)">
      <Heading level={1} type="display-1" justify="center" textWrap="balance">
        Your data.
        <br />
        <em>In your own words.</em>
      </Heading>
      <Text color="secondary" justify="center">
        Ask questions about your data and discover meaningful insights,
        without writing SQL.
      </Text>
      <HStack gap={2} wrap="wrap" hAlign="center">
        <Button
          label="Start exploring"
          href="#ask"
          variant="primary"
          icon={<Icon icon={ArrowRightIcon} size="sm" />}
        />
        {!isPhone && <Button label="See reviewed example" href="#demo" variant="ghost" />}
      </HStack>
    </VStack>
  );
}

function MetricCard() {
  return (
    <Card width="var(--landing-float-card)" padding={3}>
      <VStack gap={1}>
        <Text type="supporting">Execution limit</Text>
        <Heading level={3}>1,000 rows</Heading>
        <HStack gap={1} vAlign="center">
          <Icon icon={ArrowTrendingUpIcon} size="sm" color="info" />
          <Text type="supporting" color="secondary">Bounded result</Text>
        </HStack>
      </VStack>
    </Card>
  );
}

function SourceCard() {
  return (
    <Card width="var(--landing-float-card)" padding={3}>
      <VStack gap={1}>
        <Text type="supporting">Data source</Text>
        <HStack gap={2} vAlign="center">
          <Icon icon={CircleStackIcon} size="sm" color="success" />
          <Text weight="semibold">CSV collection</Text>
        </HStack>
        <Text type="supporting" color="secondary">Catalog approved</Text>
      </VStack>
    </Card>
  );
}

function ProductWindow({isPhone, isStacked}: {isPhone: boolean; isStacked: boolean}) {
  return (
    <Card width="100%" maxWidth="var(--landing-preview)" padding={0}>
      <Section variant="transparent" padding={2} dividers={['bottom']}>
        <HStack gap={2} vAlign="center">
          <Text color="secondary">●</Text>
          <Text color="secondary">●</Text>
          <Text color="secondary">●</Text>
          <StackItem size="fill">
            <Text type="supporting" color="secondary" justify="center">
              Illustrative preview · synthetic CSV data
            </Text>
          </StackItem>
          {!isPhone && <Token label="Catalog approved" />}
        </HStack>
      </Section>
      {isStacked ? (
        <Section variant="transparent" padding={isPhone ? 3 : 4}>
          <AnalysisPreview isPhone={isPhone} />
        </Section>
      ) : (
        <HStack vAlign="stretch">
          <Section
            variant="warm"
            width="var(--landing-sidebar)"
            padding={3}
            dividers={['end']}>
            <VStack gap={3}>
              <Text weight="semibold">Text-to-SQL</Text>
              <HStack gap={2} vAlign="center">
                <Icon icon={SparklesIcon} size="sm" />
                <Text weight="semibold">New analysis</Text>
              </HStack>
              <VStack gap={2}>
                <Text type="supporting">New analysis</Text>
                <Text type="supporting">Data source</Text>
                <Text type="supporting">Product overview</Text>
              </VStack>
              <Text type="supporting" color="secondary">Read-only execution</Text>
            </VStack>
          </Section>
          <StackItem size="fill">
            <Section variant="transparent" padding={2}>
              <AnalysisPreview isPhone={false} />
            </Section>
          </StackItem>
        </HStack>
      )}
    </Card>
  );
}

function AnalysisPreview({isPhone}: {isPhone: boolean}) {
  return (
    <VStack gap={2}>
      <HStack gap={2} vAlign="center">
        <Icon icon={MagnifyingGlassIcon} size="sm" />
        <Token label="What is net revenue by region?" />
      </HStack>
      <HStack gap={2} vAlign="center">
        <Icon icon={SparklesIcon} size="md" color="info" />
        <Text weight="semibold">North has the highest net revenue in this reviewed example.</Text>
      </HStack>
      <PreviewResultTable isPhone={isPhone} />
    </VStack>
  );
}

function PreviewResultTable({isPhone}: {isPhone: boolean}) {
  return (
    <Table density="compact" dividers="grid">
      <TableHeader>
        <TableRow>
          <TableHeaderCell>Region</TableHeaderCell>
          <TableHeaderCell>Net revenue</TableHeaderCell>
        </TableRow>
      </TableHeader>
      <TableBody>
        <TableRow><TableCell>North</TableCell><TableCell>2,680.25</TableCell></TableRow>
        <TableRow><TableCell>South</TableCell><TableCell>980.50</TableCell></TableRow>
        {!isPhone && <TableRow><TableCell>West</TableCell><TableCell>760.00</TableCell></TableRow>}
      </TableBody>
    </Table>
  );
}

function CapabilityCards({isStacked}: {isStacked: boolean}) {
  const cards = [
    <CapabilityCard
      key="ask"
      variant="blue"
      icon={ChatBubbleLeftRightIcon}
      title="Ask naturally."
      body="Ask the reviewed revenue question in plain English, without writing SQL."
      visual={<QuestionVisual />}
      isStacked={isStacked}
    />,
    <CapabilityCard
      key="visual"
      variant="peach"
      icon={ChartBarIcon}
      title="Inspect the result."
      body="Read the exact bounded rows returned by the approved query."
      visual={<MiniResults />}
      isStacked={isStacked}
    />,
    <CapabilityCard
      key="trust"
      variant="lilac"
      icon={SparklesIcon}
      title="Understand confidently."
      body="See the SQL, data sources, validation, and approval state behind every answer."
      visual={<MiniSql />}
      isStacked={isStacked}
    />,
  ];
  return isStacked
    ? <VStack gap={3}>{cards}</VStack>
    : <HStack gap={3} vAlign="stretch">{cards}</HStack>;
}

function CapabilityCard({variant, icon, title, body, visual, isStacked}: {
  variant: 'blue' | 'peach' | 'lilac';
  icon: typeof ChatBubbleLeftRightIcon;
  title: string;
  body: string;
  visual: ReactNode;
  isStacked: boolean;
}) {
  return (
    <StackItem size="fill">
      <Section
        variant={variant}
        padding={4}
        height={isStacked ? undefined : 'var(--landing-capability-height)'}
        style={{borderRadius: 'var(--radius-container)'}}>
        <VStack gap={3}>
          <Icon icon={icon} size="lg" color="info" />
          <VStack gap={1}>
            <Heading level={3}>{title}</Heading>
            <Text color="secondary">{body}</Text>
          </VStack>
          {visual}
        </VStack>
      </Section>
    </StackItem>
  );
}

function QuestionVisual() {
  return (
    <Card padding={2}>
      <HStack gap={2} vAlign="center">
        <Icon icon={MagnifyingGlassIcon} size="sm" />
        <StackItem size="fill"><Text type="supporting">Net revenue by region?</Text></StackItem>
        <Icon icon={ArrowRightIcon} size="sm" />
      </HStack>
    </Card>
  );
}

function MiniResults() {
  return (
    <Card padding={2}>
      <VStack gap={1}>
        <HStack hAlign="between"><Text type="supporting">North</Text><Text type="supporting" weight="semibold">2,680.25</Text></HStack>
        <HStack hAlign="between"><Text type="supporting">South</Text><Text type="supporting" weight="semibold">980.50</Text></HStack>
      </VStack>
    </Card>
  );
}

function MiniSql() {
  return (
    <CodeBlock
      language="sql"
      code={'SELECT region,\n  SUM(net_revenue)\nFROM sales\nGROUP BY region;'}
      hasLineNumbers
    />
  );
}

function DemoSection({isStacked, demoView, onDemoViewChange}: {
  isStacked: boolean;
  demoView: DemoView;
  onDemoViewChange: (view: DemoView) => void;
}) {
  const copy = (
    <VStack gap={3}>
      <Text type="label">Reviewed example</Text>
      <Heading level={2} type="display-3">From a question to a business insight.</Heading>
      <Text color="secondary">
        See how a natural-language question becomes reviewed SQL, a bounded result,
        and a concise takeaway.
      </Text>
      <VStack gap={2}>
        <HStack gap={2} vAlign="center"><Token label="1" /><Text weight="semibold">Ask a question</Text></HStack>
        <HStack gap={2} vAlign="center"><Token label="2" /><Text>See the SQL</Text></HStack>
        <HStack gap={2} vAlign="center"><Token label="3" /><Text>Get the result</Text></HStack>
      </VStack>
    </VStack>
  );
  const demo = (
    <Card padding={3}>
      <VStack gap={3}>
        <HStack gap={2} vAlign="center" wrap="wrap">
          <Token label="CSV collection" />
          <StackItem size="fill"><Token label="What is net revenue by region?" /></StackItem>
        </HStack>
        <SegmentedControl
          label="Demo view"
          value={demoView}
          onChange={(value) => onDemoViewChange(value as DemoView)}
          size="sm">
          <SegmentedControlItem value="answer" label="Answer" />
          <SegmentedControlItem value="sql" label="SQL" />
          <SegmentedControlItem value="results" label="Results" />
        </SegmentedControl>
        <DemoContent view={demoView} />
      </VStack>
    </Card>
  );
  return (
    <VStack id="demo" gap={5} width="100%" maxWidth="var(--landing-content)" style={{marginInline: 'auto'}}>
      {isStacked ? (
        <VStack gap={5}>{copy}{demo}</VStack>
      ) : (
        <HStack gap={6} vAlign="start">
          <StackItem size="static" style={{width: 'var(--landing-demo-copy)'}}>{copy}</StackItem>
          <StackItem size="fill">{demo}</StackItem>
        </HStack>
      )}
    </VStack>
  );
}

function DemoContent({view}: {view: DemoView}) {
  if (view === 'sql') {
    return (
      <CodeBlock
        title="reviewed_revenue_by_region.sql"
        language="sql"
        code={'SELECT region,\n  SUM(net_revenue) AS net_revenue\nFROM sales\nGROUP BY region\nORDER BY region DESC\nLIMIT 1000;'}
        hasLineNumbers
      />
    );
  }
  if (view === 'results') {
    return <PreviewResultTable isPhone={false} />;
  }
  return (
    <Section variant="lilac" padding={3}>
      <HStack gap={2} vAlign="center">
        <Icon icon={SparklesIcon} size="md" color="info" />
        <Text>North has the highest net revenue at 2,680.25 in this illustrative CSV result.</Text>
      </HStack>
    </Section>
  );
}

function HowItWorks({isStacked}: {isStacked: boolean}) {
  const steps = [
    <Step key="connect" icon={CircleStackIcon} title="Connect your data" body="Upload a CSV and review its inferred structure." />,
    <Step key="ask" icon={ChatBubbleLeftRightIcon} title="Ask a question" body="Use natural language to explore supported questions." />,
    <Step key="answer" icon={ChartBarIcon} title="Explore the answer" body="Review the SQL, evidence, result table, and execution bounds." />,
  ];
  return (
    <VStack gap={5} width="100%" maxWidth="var(--workspace-content)" style={{marginInline: 'auto'}}>
      <VStack gap={1} hAlign="center">
        <Heading level={2} type="display-3" justify="center">How it works.</Heading>
        <Text color="secondary" justify="center">Go from an approved data catalog to a reviewed answer in three steps.</Text>
      </VStack>
      {isStacked ? (
        <VStack gap={4}>{steps}</VStack>
      ) : (
        <HStack gap={4} width="100%" vAlign="start">
          <StackItem size="fill">{steps[0]}</StackItem>
          <StackItem size="static">
            <Icon icon={ArrowRightIcon} size="md" color="secondary" />
          </StackItem>
          <StackItem size="fill">{steps[1]}</StackItem>
          <StackItem size="static">
            <Icon icon={ArrowRightIcon} size="md" color="secondary" />
          </StackItem>
          <StackItem size="fill">{steps[2]}</StackItem>
        </HStack>
      )}
    </VStack>
  );
}

function Step({icon, title, body}: {
  icon: typeof CircleStackIcon;
  title: string;
  body: string;
}) {
  return (
    <HStack gap={3} vAlign="start" width="100%">
      <StackItem size="static">
        <Section variant="blue" padding={2}><Icon icon={icon} size="md" color="info" /></Section>
      </StackItem>
      <StackItem size="fill">
        <VStack gap={0}>
          <Text weight="semibold">{title}</Text>
          <Text type="supporting" color="secondary">{body}</Text>
        </VStack>
      </StackItem>
    </HStack>
  );
}

function TrustSection({isStacked}: {isStacked: boolean}) {
  const copy = (
    <VStack gap={2}>
      <Heading level={2} type="display-3">Intelligence you can trust.</Heading>
      <Text color="secondary">
        Stay in control with transparent SQL, deterministic validation,
        explicit approval, and clear data sources.
      </Text>
    </VStack>
  );
  const controls = (
    <VStack gap={3}>
      <TrustRow icon={CodeBracketIcon} title="Transparent SQL" body="See, copy, and revise the generated SQL." />
      <TrustRow icon={ShieldCheckIcon} title="Query validation" body="The server checks schema, policy, and execution bounds." />
      <TrustRow icon={CircleStackIcon} title="Source attribution" body="Trace the analysis to approved relations and evidence." />
    </VStack>
  );
  const code = (
    <VStack width="100%">
      <CodeBlock
        title="reviewed_query.sql"
        language="sql"
        code={'SELECT region,\n  SUM(net_revenue)\nFROM sales\nGROUP BY region\nLIMIT 1000;'}
        hasLineNumbers
        hasCopyButton
      />
    </VStack>
  );
  return (
    <VStack gap={5} width="100%" maxWidth="var(--workspace-content)" style={{marginInline: 'auto'}}>
      {isStacked ? (
        <VStack gap={5}>{copy}{controls}{code}</VStack>
      ) : (
        <Grid columns={3} columnGap={6} width="100%" align="start">
          {copy}
          {controls}
          {code}
        </Grid>
      )}
    </VStack>
  );
}

function TrustRow({icon, title, body}: {icon: typeof CodeBracketIcon; title: string; body: string}) {
  return (
    <HStack gap={3} vAlign="start">
      <StackItem size="static">
        <Section variant="warm" padding={2} width="var(--landing-icon-surface)">
          <Icon icon={icon} size="md" />
        </Section>
      </StackItem>
      <StackItem size="fill">
        <VStack gap={0}>
          <Text weight="semibold">{title}</Text>
          <Text type="supporting" color="secondary">{body}</Text>
        </VStack>
      </StackItem>
    </HStack>
  );
}

function Footer({isStacked}: {isStacked: boolean}) {
  const brand = (
    <VStack gap={1}>
      <HStack gap={2} vAlign="center">
        <Icon icon={ArrowTrendingUpIcon} size="md" />
        <Text weight="semibold">Text-to-SQL</Text>
      </HStack>
      <Text type="supporting" color="secondary">A trust-first Text-to-SQL workbench.</Text>
    </VStack>
  );
  if (isStacked) {
    return (
      <VStack gap={4}>
        {brand}
        <HStack gap={2} wrap="wrap">
          <Button label="Product" href="#product" variant="ghost" size="sm" />
          <Button label="How it works" href="#how-it-works" variant="ghost" size="sm" />
          <Button label="Open workspace" href="#ask" variant="ghost" size="sm" />
        </HStack>
      </VStack>
    );
  }
  return (
    <HStack gap={6} hAlign="between" vAlign="start">
      {brand}
      <VStack gap={1}>
        <Text weight="semibold">Product</Text>
        <Text type="supporting">Overview</Text>
        <Text type="supporting">Features</Text>
      </VStack>
      <VStack gap={1}>
        <Text weight="semibold">Resources</Text>
        <Text type="supporting">Workflow</Text>
        <Text type="supporting">Trust model</Text>
      </VStack>
      <HStack gap={2}>
        <Icon icon={ShieldCheckIcon} size="sm" />
        <Text type="supporting">Local-first workspace</Text>
      </HStack>
    </HStack>
  );
}
