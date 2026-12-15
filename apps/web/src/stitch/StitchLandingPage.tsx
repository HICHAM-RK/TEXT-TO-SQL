import {useEffect} from 'react';
import type {CSSProperties} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {StitchSurface} from './components';
import {Grid} from '@astryxdesign/core/Grid';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Icon} from '@astryxdesign/core/Icon';
import {MessageSquare, ChartNoAxesColumn, Sparkles, Search, ArrowUp} from 'lucide-react';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {stitchLandingTheme as stitchTheme} from './built/stitch-landing.js';
import './built/stitch-landing.css';
import {StitchAction, StitchHeading, StitchRegion, StitchText, StitchBrand} from './components';
import {StitchProductPreview} from './ProductPreview';
import {HeroIllustrations} from './HeroIllustrations';
import {SourceLogos} from './SourceLogos';
import {StitchFooter} from './Footer';
import {StitchInteractiveDemo} from './InteractiveDemo';
import {StitchHowItWorks, StitchTrust, StitchFinalCta} from './LandingSections';

export function StitchLandingPage() {
  useEffect(() => {
    const section = document.getElementById(window.location.hash.slice(1));
    section?.scrollIntoView({block:'start'});
  }, []);
  const mobile = useMediaQuery('(max-width: 767px)');
  const compact = useMediaQuery('(max-width: 1023px)');
  return <Theme theme={stitchTheme} mode="light">
    <VStack role="main" aria-label="Text-to-SQL overview" gap={0} style={{background: 'var(--color-background-body)',
      '--stitch-page-margin': mobile ? 'var(--stitch-space-16)' : 'var(--stitch-space-64)'} as CSSProperties}>
      <StitchSurface padding={0} style={{background: 'var(--stitch-hero)', paddingTop: 'var(--stitch-space-24)', paddingBottom: 'var(--stitch-section)', overflow: 'clip'}}>
        <StitchRegion>
          <HStack hAlign="between" vAlign="center" height="var(--stitch-nav-height)">
            <StitchBrand />
            {!mobile && <HStack gap={8}><StitchAction label="Product" target="product" secondary /><StitchAction label="How it works" target="how-it-works" secondary /><StitchAction label="GitHub" href="https://github.com/HICHAM-RK/TEXT-TO-SQL" external secondary /></HStack>}
            <StitchAction label="Get started" />
          </HStack>
          <VStack gap={6} hAlign="center" style={{paddingTop: 'var(--stitch-space-64)'}}>
            <StitchHeading level={1} mobile={mobile} centered>Your data.<br /><em>In your own words.</em></StitchHeading>
            <VStack maxWidth="var(--stitch-hero-copy)"><StitchText token="body-lg" centered>Ask questions, explore your database and turn raw data into meaningful insights. No SQL required.</StitchText></VStack>
            <HStack gap={4} wrap="wrap" hAlign="center"><StitchAction label="Start exploring" /></HStack>
          </VStack>
          <VStack width="100%" maxWidth="var(--stitch-preview)" style={{position: 'relative', marginInline: 'auto', marginTop: 'var(--stitch-space-56)'}}>
            {!compact && <HeroIllustrations />}
            <StitchProductPreview mobile={mobile} />
          </VStack>
        </StitchRegion>
      </StitchSurface>
      <StitchRegion id="product" style={{paddingBlock: 'var(--stitch-space-80)'}}>
        <VStack gap={4} hAlign="center">
          <StitchHeading mobile={mobile} centered>An AI data analyst for your database.</StitchHeading>
          <VStack maxWidth="var(--stitch-product-copy)"><StitchText token="body-lg" centered>Turn natural language questions into accurate SQL, visual insights and business answers across your existing data.</StitchText></VStack>
          <SourceLogos />
        </VStack>
      </StitchRegion>
      <StitchCapabilities mobile={mobile} />
      <StitchInteractiveDemo mobile={compact} />
      <StitchHowItWorks mobile={mobile} />
      <StitchTrust mobile={compact} />
      <StitchFinalCta mobile={mobile} />
      <StitchFooter mobile={mobile} />
    </VStack>
  </Theme>;
}

function StitchCapabilities({mobile}: {mobile: boolean}) {
  const cards = [
    {title: 'Ask naturally.', body: 'Get answers to data questions in plain English, no SQL needed.', tone: 'blue', icon: MessageSquare},
    {title: 'Explore visually.', body: 'Turn results into clear, interactive charts and tables in seconds.', tone: 'peach', icon: ChartNoAxesColumn},
    {title: 'Understand confidently.', body: 'See the SQL, data sources and reasoning behind every answer.', tone: 'lilac', icon: Sparkles},
  ];
  return <StitchRegion id="features" style={{paddingBlock: 'var(--stitch-space-40)'}}>
    <Grid columns={mobile ? 1 : 3} gap={6}>
    {cards.map((card, index) => <StitchSurface key={card.title} padding={8} style={{background: `var(--stitch-card-${card.tone})`, borderRadius: 'var(--radius-page)', minWidth: 0}}>
      <VStack gap={6} height="100%" vAlign="between">
        <VStack gap={2}><HStack style={{color: `var(--stitch-icon-${card.tone})`, marginBottom: 'var(--spacing-2)'}}><Icon icon={card.icon} size="lg" /></HStack><StitchHeading level={3}>{card.title}</StitchHeading><StitchText>{card.body}</StitchText></VStack>
        {index === 0 && <StitchSurface padding={3} style={{background: 'var(--color-background-surface)', borderRadius: 'var(--radius-full)', boxShadow: 'var(--stitch-shadow-inset)'}}><HStack gap={2} hAlign="between" vAlign="center"><Icon icon={Search} size="sm" /><Text type="supporting">Top products by revenue?</Text><HStack hAlign="center" vAlign="center" style={{width: 'var(--stitch-space-28)', height: 'var(--stitch-space-28)', borderRadius: 'var(--radius-full)', background: 'var(--color-text-primary)', color: 'var(--color-background-surface)', flexShrink: 0}}><Icon icon={ArrowUp} size="sm" /></HStack></HStack></StitchSurface>}
        {index === 1 && <HStack gap={2} vAlign="end" height="var(--stitch-space-80)" aria-hidden="true">{[28, 36, 32, 48, 56, 48, 64].map((height, bar) => <StitchSurface key={bar} padding={0} width="100%" height={`var(--stitch-space-${height})`} style={{background: 'var(--stitch-chart-peach)', opacity: [0.3, 0.4, 0.45, 0.6, 0.75, 0.8, 1][bar], borderRadius: 'var(--stitch-radius-small) var(--stitch-radius-small) 0 0'}} />)}</HStack>}
        {index === 2 && <CodeBlock language="sql" hasLineNumbers hasLanguageLabel={false} hasCopyButton={false} width="100%" isWrapped size="sm" code={'SELECT product, revenue\nFROM sales\nORDER BY revenue DESC;'} />}
      </VStack>
    </StitchSurface>)}
    </Grid>
  </StitchRegion>;
}
