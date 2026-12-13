import {defineTheme} from '@astryxdesign/core/theme';
import {stitchLandingTheme} from './built/stitch-landing.js';

export const workspaceTheme = defineTheme({
  name: 'stitch-workspace',
  extends: stitchLandingTheme,
  tokens: {'--color-text-secondary': '#5E6167'},
  localTokens: {
    '--schema-inspector': '288px',
    '--studio-editor-height': '222px',
    '--studio-lilac': '#F1ECF5',
    '--schema-height': '480px',
    '--schema-dot': '#D8D8D4',
    '--schema-node': '206px',
    '--schema-title': '36px',
    '--schema-mono': 'ui-monospace, Menlo, monospace',
    '--schema-shadow': '0 4px 14px rgb(23 25 28 / 6%)',
    '--workspace-sidebar-width': '240px',
    '--workspace-home-width': '768px',
    '--analysis-width': '1152px',
    '--analysis-panel-height': '320px',
    '--workspace-status-background': '#EAF4EF',
    '--workspace-status-border': '1px solid rgb(38 122 81 / 25%)',
    '--workspace-card-blue': 'rgb(212 227 251 / 55%)',
    '--workspace-card-sage': 'rgb(220 235 220 / 60%)',
    '--workspace-card-peach': 'rgb(251 225 207 / 55%)',
  },
  components: {
    button: {base: {fontWeight: '400', borderRadius: '8px', height: '36px'}, 'variant:secondary': {border: '1px solid #E5E5E2'}},
    'text-area': {base: {fontSize: '16px', lineHeight: '24px', resize: 'none'}},
  },
});
