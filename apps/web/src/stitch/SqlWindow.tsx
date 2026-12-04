import {useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {CodeBlock} from '@astryxdesign/core/CodeBlock';
import {Text} from '@astryxdesign/core/Text';
import {Copy, Check, Database} from 'lucide-react';
import {StitchSurface, StitchWindowDots} from './components';

const query = "SELECT region, SUM(revenue) AS revenue\nFROM sales\nWHERE quarter = 'Q2'\nGROUP BY region\nORDER BY revenue DESC;";
// Keep identifiers intact in the narrow reference column; copying retains the source SQL.
const displayQuery = query.replace(', ', ',\n  ');

export function StitchSqlWindow() {
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'error'>('idle');
  return <VStack gap={0} width="100%" style={{minWidth: 0, border: 'var(--stitch-border)', overflow: 'hidden', background: 'var(--color-background-surface)', borderRadius: 'var(--radius-page)', boxShadow: 'var(--stitch-shadow-inset)'}}>
    <HStack hAlign="between" vAlign="center" style={{padding: 'var(--spacing-2) var(--spacing-4)', borderBottom: 'var(--stitch-border)'}}>
      <StitchWindowDots />
      <Button label={copyState === 'copied' ? 'SQL copied' : 'Copy SQL query'} isIconOnly variant="ghost" size="sm" icon={<Icon icon={copyState === 'copied' ? Check : Copy} size="sm" />} clickAction={async () => {
        try { await navigator.clipboard.writeText(query); setCopyState('copied'); }
        catch { setCopyState('error'); }
      }} />
    </HStack>
    <CodeBlock language="sql" hasLineNumbers hasCopyButton={false} hasLanguageLabel={false} width="100%" isWrapped size="sm" container="section" code={displayQuery} style={{background:'var(--color-background-surface)'}} />
    {copyState === 'error' && <Text role="status" type="supporting">Could not copy SQL. Select and copy the query manually.</Text>}
    <StitchSurface padding={3} width="100%" style={{borderTop: 'var(--stitch-border)', background: 'var(--color-background-body)'}}>
      <HStack gap={4} wrap="wrap" vAlign="center"><HStack gap={1.5} vAlign="center"><Icon icon={Database} size="sm" /><Text type="supporting">Tables:</Text><Text type="supporting" style={{fontFamily: 'var(--font-family-mono)'}}>sales</Text></HStack><HStack gap={1.5}><Text type="supporting">Regions:</Text><Text type="supporting" style={{fontFamily: 'var(--font-family-mono)'}}>all</Text></HStack></HStack>
    </StitchSurface>
  </VStack>;
}
