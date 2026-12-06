import {useRef, useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Grid} from '@astryxdesign/core/Grid';
import {Button} from '@astryxdesign/core/Button';
import {TextArea} from '@astryxdesign/core/TextArea';
import {Banner} from '@astryxdesign/core/Banner';
import {Icon} from '@astryxdesign/core/Icon';
import {Text, Heading} from '@astryxdesign/core/Text';
import {stitchTokens} from './tokens';
import {REVIEWED_QUESTION, REVIEWED_JOIN_QUESTION} from '../useCsvJourney';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {ArrowUp, ArrowUpRight, Globe, Users, ChartNoAxesColumn} from 'lucide-react';
import {WorkspaceSourceSelector} from './SourceSelector';
import type {CsvSourceResponse} from '../api';
import type {JourneyPhase} from '../useCsvJourney';
import {StitchText, StitchSurface} from './components';

const suggestions = [
  {title: 'Revenue by region', question: 'How does revenue compare across regions this quarter?', icon: Globe, tone: 'blue'},
  {title: 'Top customers', question: 'Which customers generated the highest lifetime value?', icon: Users, tone: 'sage'},
  {title: 'Product performance', question: 'Which products grew fastest over the last six months?', icon: ChartNoAxesColumn, tone: 'peach'},
] as const;

/** Questions always go through the existing server workflow, including abstention. */
export function StitchWorkspaceHome({draft, source, phase, error, onSubmit}: {
  draft: string; source: CsvSourceResponse; phase: JourneyPhase; error: string | null;
  onSubmit: (question: string) => Promise<void>;
}) {
  const [question, setQuestion] = useState(draft);
  const input = useRef<HTMLTextAreaElement>(null);
  const mobile = useMediaQuery('(max-width: 767px)');
  const busy = phase === 'submitting';
  const [fontSize, metrics] = stitchTokens.fontSize[mobile ? 'headline-lg-mobile' : 'headline-lg'];
  return <VStack role="main" gap={8} hAlign="center" vAlign="center" style={{flex: 1, position: 'relative', padding: 'var(--stitch-space-64) var(--stitch-space-32)'}}>
    <VStack gap={8} width="100%" style={{maxWidth: 'var(--workspace-home-width)'}}>
      <VStack gap={2} hAlign="center">
        <Heading level={1} justify="center" style={{fontSize, ...metrics, fontFamily: 'var(--font-family-heading)', margin: 0}}>What would you like to understand?</Heading>
        <StitchText token="body-lg" centered>Explore your data, one question at a time.</StitchText>
      </VStack>
      {busy && <Text role="status">Preparing and validating your query…</Text>}
      {error && <Banner status="error" title="The question could not be prepared" description={error} />}
      {source.files.length > 1 && source.catalog.relationship_count === 0 && <Banner status="warning" title="A relationship is required" description="Approve the relationship in Data sources before asking a question that joins files." />}
      <StitchSurface padding={4} style={{background: 'var(--color-background-surface)', border: 'var(--stitch-border)', borderRadius: 'var(--radius-page)', boxShadow: 'var(--stitch-shadow-inset)'}}>
        <VStack gap={4}>
          <TextArea ref={input} label="Ask a question about your data" isLabelHidden value={question} onChange={setQuestion} rows={3} placeholder="Ask anything about your data…" isDisabled={busy} width="100%" controlStyle={{border: 0, background: 'transparent', boxShadow: 'none'}} />
          <HStack gap={4} hAlign="between" vAlign="center" wrap="wrap" style={{paddingTop: 'var(--spacing-1)', borderTop: 'var(--stitch-border)'}}>
            <WorkspaceSourceSelector name={source.files.map(file => file.original_name).join(' · ')} label="Question data source" />
            <Button label="Ask" variant="primary" endContent={<Icon icon={ArrowUp} size="sm" />} isLoading={busy} isDisabled={!question.trim() || busy} onClick={() => void onSubmit(question.trim())} style={{borderRadius: 'var(--radius-full)'}} />
          </HStack>
        </VStack>
      </StitchSurface>
      <Grid columns={mobile ? 1 : 3} gap={4} aria-label="Suggested analyses">
        {suggestions.map(({title, question: suggestion, icon, tone}) => <Button key={title} label={title + " " + suggestion} variant="ghost" isDisabled={busy} onClick={() => {setQuestion(suggestion); input.current?.focus();}} style={{height: 'auto', padding: 'var(--spacing-6)', whiteSpace: 'normal', textAlign: 'left', background: `var(--workspace-card-${tone})`, border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)'}}>
          <VStack gap={4} width="100%">
            <HStack hAlign="between" vAlign="center"><HStack hAlign="center" vAlign="center" style={{width: 'var(--stitch-space-32)', height: 'var(--stitch-space-32)', borderRadius: 'var(--radius-element)', background: 'var(--color-background-surface)', color: `var(--stitch-icon-${tone})`}}><Icon icon={icon} size="sm" /></HStack><Icon icon={ArrowUpRight} size="sm" /></HStack>
            <VStack gap={1}><Text weight="medium">{title}{' '}</Text><StitchText token="label-md">{suggestion}</StitchText></VStack>
          </VStack>
        </Button>)}
      </Grid>
      <HStack gap={2} hAlign="center" wrap="wrap" style={mobile ? undefined : {position: 'absolute', bottom: 'var(--stitch-space-32)', insetInline: 'var(--stitch-space-32)'}}><Text type="supporting">Reviewed CSV example:</Text><Button label={source.files.length > 1 ? REVIEWED_JOIN_QUESTION : REVIEWED_QUESTION} variant="ghost" size="sm" isDisabled={busy} onClick={() => {setQuestion(source.files.length > 1 ? REVIEWED_JOIN_QUESTION : REVIEWED_QUESTION); input.current?.focus();}} /></HStack>
    </VStack>
  </VStack>;
}
