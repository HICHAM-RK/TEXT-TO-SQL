import {StitchSurface, StitchBrand, StitchWindowDots} from './components';
import {Icon} from '@astryxdesign/core/Icon';
import {Home, Database, GitBranch, History, Bookmark, Settings, Plus, ChevronDown, User, TrendingUp, ArrowUp} from 'lucide-react';
import {Grid, GridSpan} from '@astryxdesign/core/Grid';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {SampleMonthlyChart} from './SampleCharts';

export function StitchProductPreview({mobile}: {mobile: boolean}) {
  return <StitchSurface padding={0} width="100%" maxWidth="var(--stitch-preview-window)"
    aria-label="Illustrative product preview with sample data"
    style={{marginInline: 'auto', position: 'relative', zIndex: 1, border: 'var(--stitch-border)',
      borderRadius: 'var(--radius-page)', boxShadow: 'var(--stitch-shadow-elevated)', overflow: 'hidden'}}>
    <Grid columns={mobile ? 1 : 4} gap={0}>
    {!mobile && <StitchSurface padding={4} style={{background: 'var(--color-background-body)', borderRight: 'var(--stitch-border)'}}>
      <VStack gap={4} height="100%" vAlign="between">
        <VStack gap={4}>
          <StitchWindowDots />
          <StitchBrand />
          <StitchSurface padding={2} style={{border: 'var(--stitch-border)', borderRadius: 'var(--radius-element)', background: 'var(--color-background-surface)'}}><HStack gap={2} vAlign="center"><Icon icon={Plus} size="sm" /><Text type="label">New analysis</Text></HStack></StitchSurface>
          <VStack gap={1}>{[{label:'Workspace', icon:Home}, {label:'Data sources', icon:Database}, {label:'Schema explorer', icon:GitBranch}, {label:'Query history', icon:History}, {label:'Saved insights', icon:Bookmark}].map(({label, icon}) =>
            <HStack key={label} gap={2} vAlign="center" style={{padding: 'var(--stitch-space-6) var(--spacing-2)', borderRadius: 'var(--radius-element)', background: label === 'Workspace' ? 'var(--color-background-muted)' : 'transparent'}}><Icon icon={icon} size="sm" /><Text type="supporting">{label}</Text></HStack>)}</VStack>
        </VStack>
        <HStack gap={2} vAlign="center" style={{borderTop: 'var(--stitch-border)', paddingTop: 'var(--spacing-2)'}}><Icon icon={Settings} size="sm" /><Text type="supporting">Settings</Text></HStack>
      </VStack>
    </StitchSurface>}
    <GridSpan columns={mobile ? 1 : 3} style={{minWidth: 0}}><StitchSurface padding={6} style={{background: 'var(--color-background-surface)', minWidth: 0}}>
      <VStack gap={4}>
        <HStack hAlign="end" gap={4} vAlign="center"><HStack gap={2} vAlign="center" style={{border: 'var(--stitch-border)', padding: 'var(--stitch-space-6) var(--spacing-3)', borderRadius: 'var(--radius-full)'}}><Text type="supporting" style={{color:'var(--stitch-success)'}}>●</Text><Text type="supporting">Sales database</Text><Icon icon={ChevronDown} size="sm" /></HStack><Text type="supporting">A</Text></HStack>
        <HStack gap={2} vAlign="center"><Icon icon={User} size="sm" /><StitchSurface padding={2} style={{background: 'var(--color-background-muted)', borderRadius: 'var(--radius-full)'}}>
          <Text type="supporting">How has our revenue evolved over the last six months?</Text>
        </StitchSurface></HStack>
        <HStack gap={2} vAlign="center"><Icon icon={TrendingUp} size="sm" /><Text type="label">Revenue increased by 24.8% over the last six months.</Text></HStack>
        <StitchSurface padding={4} style={{border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)'}}><SampleMonthlyChart /></StitchSurface>
        <StitchSurface padding={3} style={{border: 'var(--stitch-border)', borderRadius: 'var(--radius-full)', background: 'var(--color-background-body)'}}>
          <HStack hAlign="between" vAlign="center"><Text type="supporting">Ask a follow-up question...</Text><Icon icon={ArrowUp} size="sm" /></HStack>
        </StitchSurface>
      </VStack>
    </StitchSurface></GridSpan>
    </Grid>
  </StitchSurface>;
}
