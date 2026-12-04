import {Fragment} from 'react';
import {StitchSurface} from './components';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Grid, GridSpan} from '@astryxdesign/core/Grid';
import {Heading} from '@astryxdesign/core/Text';
import {stitchTokens} from './tokens';
import {Icon} from '@astryxdesign/core/Icon';
import {StitchSqlWindow} from './SqlWindow';
import {ArrowRight as ArrowRightIcon, Database as CircleStackIcon,
  MessageSquare as ChatBubbleLeftIcon, ChartNoAxesColumn as ChartBarIcon,
  CodeXml as CodeBracketIcon, ShieldCheck as ShieldCheckIcon, Layers as Square3Stack3DIcon} from 'lucide-react';
import {StitchAction, StitchHeading, StitchRegion, StitchText} from './components';

const steps = [
  {title: 'Connect a database', body: 'Link your data in a few clicks.', icon: CircleStackIcon, tone: 'blue'},
  {title: 'Ask a question', body: 'Use natural language to explore your data.', icon: ChatBubbleLeftIcon, tone: 'peach'},
  {title: 'Explore the answer', body: 'Get a clear answer, visualizations and the SQL behind it.', icon: ChartBarIcon, tone: 'lilac'},
] as const;
const pillars = [
  {title: 'Transparent SQL', body: 'See, edit and reuse the generated SQL.', icon: CodeBracketIcon, tone: 'blue'},
  {title: 'Query validation', body: 'We verify your query against your schema before execution.', icon: ShieldCheckIcon, tone: 'sage'},
  {title: 'Source attribution', body: 'Know which tables and data sources were used.', icon: Square3Stack3DIcon, tone: 'peach'},
] as const;

function Feature({title, body, icon, tone, compact = false}: {
  title: string; body: string; icon: typeof CircleStackIcon; tone: string; compact?: boolean;
}) {
  const [fontSize, metrics] = stitchTokens.fontSize[compact ? 'label-lg' : 'title-md'];
  return <HStack gap={4} vAlign="start" style={{minWidth: 0}}>
    <HStack hAlign="center" vAlign="center" style={{width: compact ? 'var(--stitch-icon-small)' : 'var(--stitch-icon-large)',
      height: compact ? 'var(--stitch-icon-small)' : 'var(--stitch-icon-large)',
      flexShrink: 0, borderRadius: 'var(--radius-container)', background: `var(--stitch-${tone})`,
      color: `var(--stitch-icon-${tone})`}}>
      <Icon icon={icon} size="md" />
    </HStack>
    <VStack gap={1} style={{minWidth: 0, flex: 1}}>
      <Heading level={3} style={{fontSize, ...metrics, fontFamily: 'var(--font-family-body)', margin: 0}}>{title}</Heading>
      <StitchText token="label-md">{body}</StitchText>
    </VStack>
  </HStack>;
}

export function StitchHowItWorks({mobile}: {mobile: boolean}) {
  return <StitchRegion id="how-it-works" style={{maxWidth: 'var(--stitch-how-width)', paddingBlock: 'var(--stitch-space-64)'}}>
    <VStack gap={2} hAlign="center">
      <StitchHeading mobile={mobile} centered>How it works.</StitchHeading>
      <StitchText centered>Go from a database connection to a business insight in three simple steps.</StitchText>
    </VStack>
    <Grid columns={mobile ? 1 : 11} gap={4} align="center" style={{marginTop: 'var(--stitch-space-32)'}}>
      {steps.map((step, index) => <Fragment key={step.title}>
        {index > 0 && !mobile && <HStack hAlign="center"><Icon icon={ArrowRightIcon} size="md" /></HStack>}
        <GridSpan columns={mobile ? 1 : 3}><Feature {...step} /></GridSpan>
      </Fragment>)}
    </Grid>
  </StitchRegion>;
}

export function StitchTrust({mobile}: {mobile: boolean}) {
  return <StitchRegion id="trust" style={{paddingBlock: 'var(--stitch-space-80)'}}>
    <Grid columns={mobile ? 1 : 3} gap={8} align="center">
    <VStack gap={2} style={{minWidth: 0}}>
      <StitchHeading level={2} compact>Intelligence you can trust.</StitchHeading>
      <StitchText>Stay in control with transparent SQL, query validation and clear data sources.</StitchText>
    </VStack>
    <VStack gap={6} style={{minWidth: 0}}>{pillars.map(pillar => <Feature key={pillar.title} {...pillar} compact />)}</VStack>
    <StitchSqlWindow />
    </Grid>
  </StitchRegion>;
}

export function StitchFinalCta({mobile}: {mobile: boolean}) {
  return <StitchRegion style={{paddingBlock: 'var(--stitch-space-40)'}}>
    <StitchSurface padding={0} style={{background: 'var(--stitch-cta)', borderRadius: 'var(--radius-page)',
      paddingBlock: 'var(--stitch-space-64)', paddingInline: 'var(--stitch-space-32)',
      border: 'var(--stitch-border)'}}>
      <VStack gap={4} hAlign="center">
        <StitchHeading mobile={mobile} centered>Turn your data into answers.</StitchHeading>
        <StitchText token="body-lg" centered>Start exploring your database with natural language today.</StitchText>
        <HStack gap={4} wrap="wrap" hAlign="center">
          <StitchAction label="Get started for free" />
          <StitchAction label="View live demo" secondary />
        </HStack>
      </VStack>
    </StitchSurface>
  </StitchRegion>;
}
