import {useState, type ReactNode} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Text} from '@astryxdesign/core/Text';
import {Icon} from '@astryxdesign/core/Icon';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {Home, Database, GitBranch, CodeXml, History, Bookmark, Settings, Plus, Menu, ChevronRight} from 'lucide-react';
import {WorkspaceSourceSelector} from './SourceSelector';
import {stitchWorkspaceTheme} from './built/stitch-workspace.js';
import {StitchBrand} from './components';
import './built/stitch-landing.css';
import './built/stitch-workspace.css';

const navigation = [
  {label: 'Workspace', icon: Home, href: '#ask'},
  {label: 'Data sources', icon: Database, href: '#sources'},
  {label: 'Schema explorer', icon: GitBranch, href: '#schema'},
  {label: 'SQL Studio', icon: CodeXml, href: '#sql'},
  {label: 'Query history', icon: History, href:'#history'},
  {label: 'Saved insights', icon: Bookmark},
];

export function StitchWorkspaceShell({children, sourceName, onNewAnalysis, history = false, studio = false, schema = false, analysis = false, sources = false, approved = true}: {
  children: ReactNode; sourceName: string; onNewAnalysis: () => void; history?: boolean; studio?: boolean; schema?: boolean; analysis?: boolean; sources?: boolean; approved?: boolean;
}) {
  const compact = useMediaQuery('(max-width: 767px)');
  const [menuOpen, setMenuOpen] = useState(false);
  return <Theme theme={stitchWorkspaceTheme} mode="light">
    <HStack gap={0} style={{minHeight: '100dvh', height: schema ? '100dvh' : undefined, background: 'var(--color-background-body)'}}>
      {(!compact || menuOpen) && <VStack role="navigation" aria-label="Application navigation" gap={6} style={{width: 'var(--workspace-sidebar-width)', flexShrink: 0, padding: 'var(--spacing-4)', borderRight: 'var(--stitch-border)', background: 'var(--color-background-muted)', position: compact ? 'fixed' : 'relative', inset: compact ? 0 : undefined, zIndex: compact ? 10 : undefined}}>
        <StitchBrand />
        <Button label="New analysis" variant="secondary" icon={<Icon icon={Plus} size="sm" />} onClick={() => {onNewAnalysis(); setMenuOpen(false);}} />
        <VStack gap={1}>{navigation.map(item => <Button key={item.label} label={item.label} href={item.href} isDisabled={!item.href} tooltip={!item.href ? 'Not available in this version' : undefined} variant={item.label === (history ? 'Query history' : studio ? 'SQL Studio' : schema ? 'Schema explorer' : sources ? 'Data sources' : 'Workspace') ? 'secondary' : 'ghost'} icon={<Icon icon={item.icon} size="sm" />} style={{justifyContent: 'flex-start'}} />)}</VStack>
        <VStack style={{marginTop: 'auto', borderTop: 'var(--stitch-border)', paddingTop: 'var(--spacing-4)'}}><Button label="Settings" variant="ghost" isDisabled tooltip="Settings are not available in this local version" icon={<Icon icon={Settings} size="sm" />} /></VStack>
        {compact && <Button label="Close navigation" onClick={() => setMenuOpen(false)} />}
      </VStack>}
      <VStack gap={0} style={{flex: 1, minWidth: 0}}>
        <HStack role="banner" gap={4} hAlign="between" vAlign="center" wrap="wrap" style={{minHeight: 'var(--stitch-space-56)', flexShrink: 0, paddingInline: schema && compact ? 'var(--spacing-3)' : 'var(--stitch-space-32)', borderBottom: 'var(--stitch-border)'}}>
          {compact ? <Button label="Open navigation" isIconOnly variant="ghost" icon={<Icon icon={Menu} size="sm" />} onClick={() => setMenuOpen(true)} /> : <HStack gap={2} vAlign="center"><Text type="supporting">Workspace</Text><Icon icon={ChevronRight} size="sm" /><Text type="supporting">{history ? 'Query history' : studio ? 'SQL Studio' : schema ? 'Schema explorer' : sources ? 'Data sources' : analysis ? 'AI Analysis' : 'New analysis'}</Text></HStack>}
          <HStack gap={4} vAlign="center">
            {approved ? <WorkspaceSourceSelector name={sourceName} compact /> : <Text type="supporting">{sourceName}</Text>}
            {!compact && approved && <HStack gap={1.5} vAlign="center" style={{background: 'var(--workspace-status-background)', border: 'var(--workspace-status-border)', borderRadius: 'var(--radius-full)', padding: 'var(--spacing-2) var(--spacing-3)'}}><Text type="supporting">Catalog approved</Text></HStack>}
            <Avatar name="Local workspace" size="sm" />
          </HStack>
        </HStack>
        <VStack style={{flex: 1, minWidth: 0}}>{children}</VStack>
      </VStack>
    </HStack>
  </Theme>;
}
