import {Circle} from 'lucide-react';
import {Icon} from '@astryxdesign/core/Icon';
import {Text} from '@astryxdesign/core/Text';

import {stateLabel} from './historyDisplay';
export function Status({value}: {value: string}) {
  const bg =
    value === 'succeeded'
      ? 'var(--workspace-status-background)'
      : value === 'failed'
        ? 'var(--workspace-card-peach)'
        : 'var(--color-background-muted)';
  return (
    <Text
      type="supporting"
      style={{
        background: bg,
        border: 'var(--stitch-border)',
        padding: 'var(--spacing-1) var(--spacing-2)',
        borderRadius: 'var(--radius-full)',
        whiteSpace: 'nowrap',
      }}
    >
      <Icon
        icon={Circle}
        size="xsm"
        aria-hidden="true"
        style={{
          width: '.45em',
          height: '.45em',
          fill: 'currentColor',
          marginRight: 'var(--spacing-1)',
          color:
            value === 'succeeded'
              ? 'var(--stitch-success)'
              : value === 'failed'
                ? 'var(--stitch-error)'
                : 'inherit',
        }}
      />
      {stateLabel(value)}
    </Text>
  );
}
