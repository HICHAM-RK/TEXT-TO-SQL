import type {CSSProperties, ReactNode} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {StitchText} from './components';

function MetricCard({children, style}: {children: ReactNode; style: CSSProperties}) {
  return <VStack gap={2} style={{position: 'absolute', zIndex: 2,
    width: 'var(--stitch-floating-width)', padding: 'var(--stitch-space-16)',
    background: 'var(--stitch-floating-surface)', border: 'var(--stitch-border)',
    borderRadius: 'var(--radius-container)', boxShadow: 'var(--stitch-shadow-elevated)', ...style}}>
    {children}
  </VStack>;
}

/** Decorative sample metrics transcribed from the approved Stitch hero. */
export function HeroIllustrations() {
  return <>
    <MetricCard style={{left: 'var(--stitch-floating-left)', top: 'var(--stitch-floating-revenue-top)', transform: 'rotate(-3deg)'}}>
      <StitchText token="label-sm">Revenue growth</StitchText>
      <Text style={{fontSize: 'var(--stitch-metric-size)', lineHeight: 'var(--stitch-metric-leading)'}} hasTabularNumbers>+24.8%</Text>
      <svg viewBox="0 0 160 44" fill="none" aria-hidden="true" style={{width: '100%', height: 'var(--stitch-space-40)', color: 'var(--stitch-icon-blue)'}}>
        <path d="M4 38 L34 26 L56 30 L88 18 L114 21 L156 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M4 38 L34 26 L56 30 L88 18 L114 21 L156 6 L156 44 L4 44 Z" fill="currentColor" fillOpacity="0.08" />
      </svg>
    </MetricCard>
    <MetricCard style={{right: 'var(--stitch-floating-source-right)', top: 'var(--stitch-floating-source-top)', transform: 'rotate(3deg)'}}>
      <StitchText token="label-sm">Data source</StitchText>
      <HStack gap={2} vAlign="center"><VStack aria-hidden="true" style={{width: 'var(--stitch-status-dot)', height: 'var(--stitch-status-dot)', borderRadius: 'var(--radius-full)', background: 'var(--stitch-icon-sage)'}} /><Text weight="medium">PostgreSQL</Text></HStack>
      <StitchText token="label-sm">Connected</StitchText>
    </MetricCard>
    <MetricCard style={{right: 'var(--stitch-floating-customers-right)', top: 'var(--stitch-space-80)', transform: 'rotate(-2deg)'}}>
      <StitchText token="label-sm">Active customers</StitchText>
      <HStack gap={2} hAlign="between" vAlign="end">
        <VStack gap={1}><Text style={{fontSize: 'var(--stitch-metric-size)', lineHeight: 'var(--stitch-metric-leading)'}} hasTabularNumbers>12,482</Text><Text type="supporting" style={{color: 'var(--stitch-icon-sage)'}}>↑ +8.2%</Text></VStack>
        <HStack gap={1.5} vAlign="end" height="var(--stitch-space-40)" aria-hidden="true">
          {['16', '20', '28', '40'].map((height, index) => <VStack key={height} style={{width: 'var(--stitch-status-dot)', height: `var(--stitch-space-${height})`, background: 'var(--stitch-chart-peach)', opacity: [0.35, 0.5, 0.75, 1][index], borderRadius: 'var(--stitch-radius-small) var(--stitch-radius-small) 0 0'}} />)}
        </HStack>
      </HStack>
    </MetricCard>
  </>;
}
