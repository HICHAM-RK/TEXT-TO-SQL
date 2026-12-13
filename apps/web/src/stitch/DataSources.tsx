import {RelationshipEditor} from './RelationshipEditor';
import {TableManagement} from './TableManagement';
import {useEffect,useState, type ComponentProps} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Grid} from '@astryxdesign/core/Grid';
import {Button} from '@astryxdesign/core/Button';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Icon} from '@astryxdesign/core/Icon';
import {Banner} from '@astryxdesign/core/Banner';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {Database, FileSpreadsheet, Fish, Layers, Search, Snowflake, Plus} from 'lucide-react';
import {listCsvSources,type CsvSourceResponse} from '../api';
import {WORKSPACE_ID} from '../useCsvJourney';
import {SourceOnboarding} from '../SourceOnboarding';
import {stitchTokens} from './tokens';
import {StitchSurface, StitchText} from './components';

const providers = [
  ['PostgreSQL', Database, 'blue', 'Relational schemas, views and operational Postgres databases.'],
  ['MySQL', Fish, 'peach', 'Production replicas and transactional MySQL instances.'],
  ['Snowflake', Snowflake, 'blue', 'Cloud data warehouses and role-scoped virtual warehouses.'],
  ['BigQuery', Search, 'lilac', 'Datasets across Google Cloud projects.'],
  ['Databricks', Layers, 'peach', 'Unity Catalog tables and SQL warehouses.'],
  ['SQLite', FileSpreadsheet, 'sage', 'Local and embedded SQLite database files.'],
] as const;
const card = {background: 'var(--color-background-surface)', border: 'var(--stitch-border)', borderRadius: 'var(--radius-container)'};

function ConnectionField({label}: {label: string}) {
  return <VStack gap={1}>
    <Text type="supporting">{label}</Text>
    <StitchSurface padding={2} style={card}><Text color="secondary">—</Text></StitchSurface>
  </VStack>;
}

function PostgresConfiguration() {
  return <VStack gap={4}>
    <ConnectionField label="Connection name" />
    <Grid columns={2} gap={4}>
      <ConnectionField label="Host" />
      <ConnectionField label="Port" />
    </Grid>
    <ConnectionField label="Database name" />
    <Grid columns={2} gap={4}>
      <ConnectionField label="Username" />
      <ConnectionField label="Password" />
    </Grid>
    <Text type="supporting">SSL / TLS</Text>
    <HStack hAlign="end" gap={2} wrap="wrap">
      <Button label="Test connection" isDisabled variant="secondary" />
      <Button label="Connect database" isDisabled variant="primary" />
    </HStack>
  </VStack>;
}

export function DataSources({onDelete, onSelect, busy, ...journey}: Omit<ComponentProps<typeof SourceOnboarding>, 'onActivate'> & {
  onSelect:(collection:CsvSourceResponse|null)=>void; onDelete: () => void; busy: boolean;
  onActivate: (ids: string[]) => Promise<boolean>;
}) {
  const [dialog, setDialog] = useState<string | null>(null);
  const narrow = useMediaQuery('(max-width: 767px)');
  const tablet = useMediaQuery('(max-width: 1199px)');
  const source = journey.source;
  const showStagedReview = source != null && source.source.status !== 'active' && !dialog;
  const [collections,setCollections]=useState<CsvSourceResponse[]>([]);
  const [listError,setListError]=useState(false);
  const [reload,retry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    listCsvSources(WORKSPACE_ID,controller.signal).then(result=>{
      if(!controller.signal.aborted){setCollections(result);setListError(false)}
    }).catch(()=>{if(!controller.signal.aborted)setListError(true)});
    return ()=>controller.abort();
  },[source,reload]);
  const [titleSize, titleMetrics] = stitchTokens.fontSize['title-lg'];
  const sectionTitle = {fontFamily: 'var(--font-family-body)', fontSize: titleSize, ...titleMetrics};
  const [fontSize, metrics] = stitchTokens.fontSize[narrow ? 'headline-lg-mobile' : 'headline-md'];
  const close = () => {if (!busy) setDialog(null);};
  return <VStack role="main" gap={8} style={{width: '100%', maxWidth: 'var(--analysis-width)', marginInline: 'auto', padding: narrow ? 'var(--spacing-4)' : 'var(--spacing-8)'}}>
    <HStack hAlign="between" vAlign="end" gap={4} wrap="wrap">
      <VStack gap={1}><Heading level={1} style={{fontFamily: 'var(--font-family-heading)',fontSize, ...metrics}}>Data sources</Heading><StitchText>Connect and manage the data behind your insights.</StitchText></VStack>
      <Button label="Add source" variant="primary" icon={<Icon icon={Plus} size="sm" />} isDisabled={!!source || busy} onClick={() => setDialog('CSV')} style={{borderRadius: 'var(--radius-full)', height: 'var(--stitch-space-40)'}} />
    </HStack>
    {journey.error && !dialog && !showStagedReview && <Banner status="error" title="Source request failed" description={journey.error} />}
    <VStack gap={4}>
      <HStack hAlign="between"><Heading level={2} style={sectionTitle}>Current connection</Heading><Text type="supporting">{source ? 1 : 0} configured</Text></HStack>
      {listError && <HStack role="alert" wrap="wrap" gap={2}><Text>Could not load CSV collections.</Text><Button label="Retry collections" onClick={()=>retry(n=>n+1)} /></HStack>}
      {collections.length>0 && <VStack gap={1}><label htmlFor="active-collection">Analytical collection</label><select id="active-collection" disabled={busy} value={source?.source.source_id??''} style={{...card,padding:'var(--spacing-2)',maxWidth:'100%',font:'inherit'}} onChange={event=>onSelect(collections.find(c=>c.source.source_id===event.target.value)??null)}>
        <option value="">Start a new collection</option>{collections.map(c=><option key={c.source.source_id} value={c.source.source_id}>{c.files.map(f=>f.original_name).join(', ')} · {c.source.source_id.slice(-8)}</option>)}
      </select></VStack>}
      <StitchSurface padding={6} style={card}><HStack hAlign="between" vAlign="center" gap={4} wrap="wrap">
        <HStack gap={4} vAlign="center"><StitchSurface padding={3} style={{background: 'var(--workspace-card-blue)', borderRadius: 'var(--radius-container)'}}><Icon icon={Database} size="sm" /></StitchSurface><VStack gap={1} style={{minWidth: 0, overflowWrap: 'anywhere'}}>
          <Text weight="medium">{source ? source.files.map(file => file.original_name).join(', ') : 'No connected sources'}</Text>
          <Text type="supporting">{source ? `CSV · ${source.catalog.relations.length} ${source.catalog.relations.length === 1 ? 'table' : 'tables'} · ${source.source.status === 'active' ? 'Catalog approved' : 'Review required'}` : 'Add a CSV file to inspect its columns and approve it for analysis.'}</Text>
        </VStack></HStack>
        <HStack gap={2} wrap="wrap">{source?.source.status === 'active' && <Button label="Explore schema" href="#schema" />}{source && <Button label={source.source.status === 'active' ? 'Inspect catalog' : 'Review catalog'} variant="secondary" onClick={() => setDialog('CSV')} />}<Button label="Delete source" variant="ghost" isDisabled={!source || busy} onClick={onDelete} /></HStack>
      </HStack></StitchSurface>
    </VStack>
    {showStagedReview && <SourceOnboarding embedded {...journey} onActivate={async ids => {
      if (await journey.onActivate(ids)) window.location.hash = 'ask';
    }} />}
    {source && <RelationshipEditor source={source} onReview={next=>{onSelect(next);setDialog("CSV")}}/>}
    {source && <TableManagement key={source.catalog.version} source={source} onChange={next=>{onSelect(next);setDialog("CSV")}} />}
    <VStack gap={4}><HStack hAlign="between" gap={2} wrap="wrap"><Heading level={2} style={sectionTitle}>Connect a new source</Heading><Text type="supporting">CSV uploads available</Text></HStack>
      <Grid columns={narrow ? 1 : tablet ? 2 : 3} gap={4}>{providers.map(([name, icon, tone, description]) =>
        <StitchSurface key={name} padding={6} style={card}><VStack gap={4} style={{height: '100%'}}>
          <HStack gap={2} vAlign="center"><StitchSurface padding={2} style={{background: `var(--stitch-${tone})`, borderRadius: 'var(--radius-element)'}}><Icon icon={icon} size="sm" /></StitchSurface><Text weight="medium">{name}</Text></HStack>
          <StitchText>{description}</StitchText><HStack style={{marginTop: 'auto'}}><Button label={`Unavailable: ${name} connection details`} variant="secondary" size="sm" style={{borderRadius: 'var(--radius-full)'}} onClick={() => setDialog(name)}>Unavailable</Button></HStack>
        </VStack></StitchSurface>)}</Grid>
    </VStack>
    <Dialog isOpen={dialog !== null} onOpenChange={open => {if (!open) close();}} width={dialog === 'CSV' ? 'min(90vw, var(--workspace-home-width))' : 'min(90vw, 32rem)'}>
      <DialogHeader title={dialog === 'CSV' ? 'CSV source' : `Connect ${dialog}`} onOpenChange={close} />
      {dialog === 'CSV' ? <SourceOnboarding embedded {...journey} onActivate={async ids => {
        if (source?.source.status === 'active') {
          window.location.hash = 'ask';
          return;
        }
        await journey.onActivate(ids);
      }} /> : <VStack gap={3}><StitchText>This workspace supports local CSV files. Database connection testing and credential configuration for {dialog} are unavailable.</StitchText>
        {dialog === 'PostgreSQL' && <PostgresConfiguration />}
        {!source && <Button label="Upload a CSV instead" onClick={() => setDialog('CSV')} />}</VStack>}
    </Dialog>
  </VStack>;
}
