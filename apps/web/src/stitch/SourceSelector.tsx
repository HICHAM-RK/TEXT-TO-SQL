import {Selector} from '@astryxdesign/core/Selector';
import {Database} from 'lucide-react';

/** The current API exposes one active collection; never advertise fictional connections. */
export function WorkspaceSourceSelector({name, label = 'Active data source', compact = false}: {
  name: string; label?: string; compact?: boolean;
}) {
  return <Selector label={label} isLabelHidden value="active" options={[{value: 'active', label: name, description: 'Approved CSV collection'}]} variant={compact ? 'secondary' : 'ghost'} size="sm" startIcon={Database} presentation="adaptive" containerStyle={{maxWidth: 'var(--workspace-sidebar-width)', minWidth: 0}} />;
}
