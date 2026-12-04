import {useState} from 'react';
import {StitchSurface} from './components';
import {Grid, GridSpan} from '@astryxdesign/core/Grid';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Table, TableHeader, TableHeaderCell, TableBody, TableRow, TableCell} from '@astryxdesign/core/Table';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {StitchHeading, StitchRegion, StitchText} from './components';
import {SampleProductChart} from './SampleCharts';

const query = "SELECT product_name,\n  SUM(revenue) AS revenue\nFROM orders\nWHERE quarter = 'Q2'\nGROUP BY product_name\nORDER BY revenue DESC\nLIMIT 5;";
type DemoView = 'answer' | 'sql' | 'results';
const steps: {view: DemoView; label: string}[] = [
  {view: 'answer', label: 'Ask a question'},
  {view: 'sql', label: 'See the SQL'},
  {view: 'results', label: 'Get the insight'},
];

export function StitchInteractiveDemo({mobile}: {mobile: boolean}) {
  const [view, setView] = useState<DemoView>('answer');
  return <StitchRegion id="demo" style={{paddingBlock: 'var(--stitch-space-80)'}}>
    <Grid columns={mobile ? 1 : 3} gap={8} align="center">
    <VStack gap={4}>
      <Text type="supporting">INTERACTIVE DEMO</Text>
      <StitchHeading mobile={mobile}>From a question to a business insight.</StitchHeading>
      <StitchText>See how a simple question becomes SQL, a visualization and a clear takeaway.</StitchText>
      <VStack gap={4}>{steps.map((step, index) => <Button key={step.view}
        label={step.label} variant="ghost" onClick={() => setView(step.view)}
        icon={<HStack hAlign="center" vAlign="center" aria-hidden="true" style={{width: 'var(--stitch-space-32)', minWidth: 'var(--stitch-space-32)', height: 'var(--stitch-space-32)', flexShrink: 0, borderRadius: 'var(--radius-full)', border: 'var(--stitch-border)', background: view === step.view ? 'var(--stitch-lilac)' : 'var(--color-background-surface)'}}><Text type="supporting">{index + 1}</Text></HStack>}
        aria-pressed={view === step.view} style={{justifyContent: 'flex-start', paddingInline: 0, gap: 'var(--stitch-space-16)', fontWeight: view === step.view ? 500 : 400}} />)}</VStack>
    </VStack>
    <GridSpan columns={mobile ? 1 : 2} style={{minWidth: 0}}><StitchSurface padding={6} style={{background: 'var(--color-background-surface)', border: 'var(--stitch-border)',
      borderRadius: 'var(--radius-page)', boxShadow: 'var(--stitch-shadow-elevated)', minWidth: 0}}>
      <VStack gap={4}>
        <HStack gap={2} wrap="wrap">
          <StitchSurface padding={2} style={{background: 'var(--stitch-lilac)', borderRadius: 'var(--radius-full)'}}>
            <Text type="supporting" color="primary">Sample data</Text>
          </StitchSurface>
          <Text type="label">Which products generated the most revenue last quarter?</Text>
        </HStack>
        <SegmentedControl label="Interactive demonstration views" value={view}
          onChange={value => {if (value === 'answer' || value === 'sql' || value === 'results') setView(value);}}>
          <SegmentedControlItem value="answer" label="Answer" />
          <SegmentedControlItem value="sql" label="SQL" />
          <SegmentedControlItem value="results" label="Results" />
        </SegmentedControl>
        {view === 'answer' && <Grid columns={mobile ? 1 : 2} gap={4} style={{gridTemplateColumns: mobile ? 'minmax(0, 1fr)' : 'repeat(2, minmax(0, 1fr))'}}>
          <CodeBlock language="sql" code={query} hasLineNumbers width="100%" isWrapped size="sm" hasLanguageLabel={false} hasCopyButton={false} />
          <StitchSurface padding={3} style={{minWidth: 0, border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)'}}><SampleProductChart /></StitchSurface>
        </Grid>}
        {view === 'sql' && <CodeBlock language="sql" code={query} hasLineNumbers hasCopyButton width="100%" isWrapped />}
        {view === 'results' && <Table>
          <TableHeader><TableRow><TableHeaderCell>Product</TableHeaderCell><TableHeaderCell>Revenue (Q2)</TableHeaderCell><TableHeaderCell>Share</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{[['Pro Plan', '€124,600', '40.4%'], ['Team Plan', '€92,300', '29.9%'], ['Business Plan', '€48,900', '15.8%']].map(row =>
            <TableRow key={row[0]}>{row.map(cell => <TableCell key={cell}>{cell}</TableCell>)}</TableRow>)}</TableBody>
        </Table>}
        <StitchSurface padding={3} style={{border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)'}}>
          <Text type="label"><strong>Pro Plan</strong> generated the most revenue in Q2, with <strong>€124.6k</strong> (43% of total revenue).</Text>
        </StitchSurface>
      </VStack>
    </StitchSurface></GridSpan>
    </Grid>
  </StitchRegion>;
}
