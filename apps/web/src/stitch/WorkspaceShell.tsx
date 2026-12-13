import {useEffect, useRef, useState, type ReactNode} from 'react';
import {Theme} from '@astryxdesign/core/theme';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Text} from '@astryxdesign/core/Text';
import {Icon} from '@astryxdesign/core/Icon';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {
  Home,
  Database,
  GitBranch,
  CodeXml,
  History,
  Bookmark,
  Settings,
  Plus,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronRight,
} from 'lucide-react';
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
  {label: 'Query history', icon: History, href: '#history'},
  {label: 'Saved insights', icon: Bookmark, href: '#insights'},
];

export function StitchWorkspaceShell({
  children,
  sourceName,
  onNewAnalysis,
  settings = false,
  insights = false,
  history = false,
  studio = false,
  schema = false,
  analysis = false,
  sources = false,
  approved = true,
}: {
  children: ReactNode;
  sourceName: string;
  onNewAnalysis: () => void;
  settings?: boolean;
  insights?: boolean;
  history?: boolean;
  studio?: boolean;
  schema?: boolean;
  analysis?: boolean;
  sources?: boolean;
  approved?: boolean;
}) {
  const compact = useMediaQuery('(max-width: 767px)');
  const [menuOpen, setMenuOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const rail = !compact && sidebarCollapsed;
  const menuToggle = useRef<HTMLButtonElement>(null);
  const closeMenu = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (compact && menuOpen) closeMenu.current?.focus();
  }, [compact, menuOpen]);
  const dismissMenu = () => {
    setMenuOpen(false);
    requestAnimationFrame(() => menuToggle.current?.focus());
  };
  const current = settings
    ? 'Settings'
    : insights
      ? 'Saved insights'
      : history
        ? 'Query history'
        : studio
          ? 'SQL Studio'
          : schema
            ? 'Schema explorer'
            : sources
              ? 'Data sources'
              : 'Workspace';
  return (
    <Theme theme={stitchWorkspaceTheme} mode="light">
      <HStack
        gap={0}
        style={{
          minHeight: '100dvh',
          height: schema ? '100dvh' : undefined,
          background: 'var(--color-background-body)',
        }}
      >
        {(!compact || menuOpen) && (
          <VStack
            role="navigation"
            onKeyDown={(event) => {
              if (compact && event.key === 'Escape') dismissMenu();
            }}
            aria-label="Application navigation"
            gap={6}
            style={{
              width: rail ? 'var(--stitch-space-56)' : 'var(--workspace-sidebar-width)',
              flexShrink: 0,
              padding: rail ? 'var(--spacing-2)' : 'var(--spacing-4)',
              borderRight: 'var(--stitch-border)',
              background: 'var(--color-background-muted)',
              position: compact ? 'fixed' : 'relative',
              inset: compact ? 0 : undefined,
              overflowY: compact ? 'auto' : undefined,
              zIndex: compact ? 10 : undefined,
            }}
          >
            <a
              aria-label="Text-to-SQL product overview"
              href="#home"
              style={{color: 'inherit', textDecoration: 'none'}}
            >
              <StitchBrand iconOnly={rail} />
            </a>
            <Button
              label="New analysis"
              isIconOnly={rail}
              tooltip={rail ? 'New analysis' : undefined}
              variant="secondary"
              icon={<Icon icon={Plus} size="sm" />}
              onClick={() => {
                onNewAnalysis();
                setMenuOpen(false);
              }}
            />
            <VStack gap={1}>
              {navigation.map((item) => (
                <Button
                  key={item.label}
                  label={item.label}
                  isIconOnly={rail}
                  tooltip={rail ? item.label : undefined}
                  href={item.href}
                  aria-current={item.label === current ? 'page' : undefined}
                  onClick={() => setMenuOpen(false)}
                  variant={item.label === current ? 'secondary' : 'ghost'}
                  icon={<Icon icon={item.icon} size="sm" />}
                  style={{justifyContent: rail ? 'center' : 'flex-start'}}
                />
              ))}
            </VStack>
            <VStack
              style={{
                marginTop: 'auto',
                borderTop: 'var(--stitch-border)',
                paddingTop: 'var(--spacing-4)',
              }}
            >
              <Button
                label="Settings"
                isIconOnly={rail}
                tooltip={rail ? 'Settings' : undefined}
                href="#settings"
                variant={settings ? 'secondary' : 'ghost'}
                aria-current={settings ? 'page' : undefined}
                onClick={() => setMenuOpen(false)}
                icon={<Icon icon={Settings} size="sm" />}
              />
            </VStack>
            {compact && <Button ref={closeMenu} label="Close navigation" onClick={dismissMenu} />}
          </VStack>
        )}
        <VStack inert={compact && menuOpen} gap={0} style={{flex: 1, minWidth: 0}}>
          <HStack
            role="banner"
            gap={4}
            hAlign="between"
            vAlign="center"
            wrap="wrap"
            style={{
              minHeight: 'var(--stitch-space-56)',
              flexShrink: 0,
              paddingInline: schema && compact ? 'var(--spacing-3)' : 'var(--stitch-space-32)',
              borderBottom: 'var(--stitch-border)',
            }}
          >
            {compact ? (
              <Button
                ref={menuToggle}
                label="Open navigation"
                aria-expanded={menuOpen}
                isIconOnly
                variant="ghost"
                icon={<Icon icon={Menu} size="sm" />}
                onClick={() => setMenuOpen(true)}
              />
            ) : (
              <HStack gap={2} vAlign="center">
                <Button
                  label={rail ? 'Expand sidebar' : 'Collapse sidebar'}
                  tooltip={rail ? 'Expand sidebar' : 'Collapse sidebar'}
                  aria-expanded={!rail}
                  isIconOnly
                  variant="ghost"
                  icon={<Icon icon={rail ? PanelLeftOpen : PanelLeftClose} size="sm" />}
                  onClick={() => setSidebarCollapsed((current) => !current)}
                />
                <Text type="supporting">Workspace</Text>
                <Icon icon={ChevronRight} size="sm" />
                <Text type="supporting">
                  {current === 'Workspace' ? (analysis ? 'AI Analysis' : 'New analysis') : current}
                </Text>
              </HStack>
            )}
            <HStack gap={4} vAlign="center">
              {approved ? (
                <WorkspaceSourceSelector name={sourceName} compact />
              ) : (
                <Text type="supporting">{sourceName}</Text>
              )}
              {!compact && approved && (
                <HStack
                  gap={1.5}
                  vAlign="center"
                  style={{
                    background: 'var(--workspace-status-background)',
                    border: 'var(--workspace-status-border)',
                    borderRadius: 'var(--radius-full)',
                    padding: 'var(--spacing-2) var(--spacing-3)',
                  }}
                >
                  <Text type="supporting">Catalog approved</Text>
                </HStack>
              )}
              <Avatar name="Local workspace" size="sm" />
            </HStack>
          </HStack>
          <VStack style={{flex: 1, minWidth: 0}}>{children}</VStack>
        </VStack>
      </HStack>
    </Theme>
  );
}
