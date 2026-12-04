import {StitchSurface} from './components';
import {Grid} from '@astryxdesign/core/Grid';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';

/** Fixed illustrative data from Stitch; never connected to production results. */
const products = [
  ['Pro Plan', '€124.6k', '100%'],
  ['Team Plan', '€92.3k', '75%'],
  ['Business Plan', '€48.9k', '40%'],
  ['Starter Plan', '€24.1k', '20%'],
  ['Enterprise', '€18.7k', '16.6667%'],
] as const;

export function SampleProductChart() {
  return <VStack gap={3} width="100%" aria-label="Sample revenue by product in Q2">
    <Text type="label" weight="medium">Revenue by product (Q2)</Text>
    {products.map(([name, value, width], index) => <Grid key={name}
      style={{gridTemplateColumns: 'minmax(0, 4fr) minmax(0, 6fr) max-content', alignItems: 'center', gap: 'var(--spacing-2)', width: '100%'}}>
      <Text type="supporting" style={{minWidth: 0}}>{name}</Text>
      <StitchSurface padding={0} height="var(--stitch-bar-thickness)" style={{background: 'var(--color-background-muted)', borderRadius: 'var(--stitch-radius-small)'}}>
        <StitchSurface padding={0} width={width} height="100%" style={{background: index === 0 ? 'var(--stitch-chart-blue)' : 'var(--stitch-blue)', borderRadius: 'var(--stitch-radius-small)', outline: 'var(--border-width) solid transparent'}} />
      </StitchSurface>
      <Text type="supporting" color="primary" justify="end" hasTabularNumbers>{value}</Text>
    </Grid>)}
  </VStack>;
}

export function SampleMonthlyChart() {
  return <VStack gap={4} width="100%" aria-label="Illustrative monthly revenue from January to June">
    <HStack hAlign="between" vAlign="center">
      <Text type="label">Monthly revenue</Text>
      <HStack gap={2}><Text weight="medium">€284.6k</Text><Text type="supporting">+24.8%</Text></HStack>
    </HStack>
    <Grid style={{gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 10fr)', gap: 'var(--spacing-2)'}}>
      <VStack height="var(--stitch-monthly-height)" vAlign="between">
        {['300k', '200k', '100k', '0'].map(label => <Text key={label} type="supporting" justify="end">{label}</Text>)}
      </VStack>
      <Grid columns={6} gap={4}>
        {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'].map((month, index) => <VStack key={month} gap={2} hAlign="center">
          <VStack height="var(--stitch-monthly-height)" width="100%" vAlign="end">
            <StitchSurface padding={0} width="100%" height={`var(--stitch-month-${index + 1})`}
              style={{background: index === 5 ? 'var(--stitch-chart-blue)' : 'var(--stitch-blue)', borderRadius: 'var(--stitch-radius-small) var(--stitch-radius-small) 0 0', outline: 'var(--border-width) solid transparent'}} />
          </VStack>
          <Text type="supporting">{month}</Text>
        </VStack>)}
      </Grid>
    </Grid>
  </VStack>;
}
