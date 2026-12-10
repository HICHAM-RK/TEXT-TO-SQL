import {Grid} from '@astryxdesign/core/Grid';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {BookOpen} from 'lucide-react';
import {StitchAction, StitchBrand, StitchRegion, StitchText} from './components';

const repository = 'https://github.com/HICHAM-RK/text-to-sql-agent-ai';

export function StitchFooter({mobile}: {mobile: boolean}) {
  return <StitchRegion style={{paddingBlock: 'var(--stitch-space-48)', borderTop: 'var(--stitch-border)'}}>
    <Grid style={{gridTemplateColumns: mobile ? 'minmax(0, 1fr)' : '2fr 1fr 1fr 2fr', gap: 'var(--stitch-space-32)'}}>
      <VStack gap={2}><StitchBrand /><StitchText token="label-md">An AI data analyst for your database.</StitchText></VStack>
      <VStack gap={2} hAlign="start"><Text type="label">Product</Text><StitchAction label="Overview" target="product" secondary compact /><StitchAction label="Features" target="features" secondary compact /><StitchAction label="Integrations" target="product" secondary compact /></VStack>
      <VStack gap={2} hAlign="start"><Text type="label">Resources</Text><Button label="Documentation" href={`${repository}#readme`} variant="ghost" style={{padding: 0, height: 'var(--stitch-space-24)', fontSize: 'var(--stitch-footer-size)'}} /><StitchAction label="Examples" secondary compact /><StitchAction label="How it works" target="how-it-works" secondary compact /></VStack>
      <HStack gap={4} wrap="wrap" hAlign={mobile ? 'start' : 'end'} vAlign="start">
        <Button label="GitHub" href={repository} variant="ghost" style={{padding: 0, height: 'var(--stitch-space-24)'}} />
        <Button label="Documentation" href={`${repository}#readme`} variant="ghost" icon={<Icon icon={BookOpen} size="sm" />} style={{padding: 0, height: 'var(--stitch-space-24)'}} />
      </HStack>
    </Grid>
    <VStack style={{marginTop: 'var(--stitch-space-32)'}}><StitchText token="label-sm">Illustrative product demo. Current workspace supports reviewed CSV analysis; other integrations and charts shown here are design previews.</StitchText></VStack>
  </StitchRegion>;
}
