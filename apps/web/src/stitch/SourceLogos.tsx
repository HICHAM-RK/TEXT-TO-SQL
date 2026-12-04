import type {ReactNode} from 'react';
import {HStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {Icon} from '@astryxdesign/core/Icon';
import {Snowflake, Layers} from 'lucide-react';

/** These simple marks are the SVG paths supplied by Stitch, not vendor logo replacements. */
function SourceMark({children}: {children: ReactNode}) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" aria-hidden="true"
    style={{width: 'var(--stitch-space-20)', height: 'var(--stitch-space-20)', color: 'var(--stitch-chart-blue)', flexShrink: 0}}>{children}</svg>;
}

export function SourceLogos() {
  const sources = [
    {name: 'PostgreSQL', mark: <SourceMark><ellipse cx="12" cy="6" rx="7" ry="3" /><path d="M5 6v12c0 1.66 3.13 3 7 3s7-1.34 7-3V6" /><path d="M5 12c0 1.66 3.13 3 7 3s7-1.34 7-3" /></SourceMark>},
    {name: 'MySQL', mark: <SourceMark><path d="M4 16c3-7 8-10 14-8-2 3-1 6 2 8-4 1-7-1-9-3-2 2-4 3-7 3z" strokeLinecap="round" strokeLinejoin="round" /></SourceMark>},
    {name: 'Snowflake', mark: <Icon icon={Snowflake} size="md" />},
    {name: 'BigQuery', mark: <SourceMark><circle cx="11" cy="11" r="6" /><path d="M16 16l4 4M9 12V9m2 3V8m2 4v-2" strokeLinecap="round" /></SourceMark>},
    {name: 'Databricks', mark: <Icon icon={Layers} size="md" />},
  ];
  return <HStack gap={8} wrap="wrap" hAlign="center" vAlign="center" style={{marginTop: 'var(--stitch-space-16)'}}>
    <Text type="supporting">Works with your data</Text>
    {sources.map(source => <HStack key={source.name} gap={2} vAlign="center" style={{color: source.name === 'Databricks' ? 'var(--stitch-chart-peach)' : 'var(--stitch-icon-blue)'}}>
      {source.mark}<Text type="label" color="primary">{source.name}</Text>
    </HStack>)}
    <Text type="supporting">and more</Text>
  </HStack>;
}
