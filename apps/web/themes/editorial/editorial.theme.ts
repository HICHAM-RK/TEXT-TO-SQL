// The editorial theme. `astryx experimental theme editor` wrote this file once and never changes it again.
// The checked settings live in editorial.settings.json and the generated editorial.settings.ts;
// change them with `astryx experimental theme editor set editorial ...`. Add your own changes below: they win over the settings.
import {defineTheme} from '@astryxdesign/core/theme';
import {editorialSettings} from './editorial.settings';

export const editorialTheme = defineTheme({
  extends: editorialSettings,
  name: 'editorial',
  typography: {
    body: {family: 'Geist', fallbacks: 'Arial, sans-serif', url: 'https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&display=swap'},
    heading: {family: 'Newsreader', fallbacks: 'Georgia, serif', url: 'https://fonts.googleapis.com/css2?family=Newsreader:ital,wght@0,400;0,500;1,400&display=swap'},
    code: {family: 'Geist Mono', fallbacks: 'monospace', url: 'https://fonts.googleapis.com/css2?family=Geist+Mono&display=swap'},
  },
  tokens: {
    '--color-background-body': '#FAFAF8',
    '--color-background-surface': '#FFFFFF',
    '--color-background-card': '#FFFFFF',
    '--color-background-muted': '#F2F2EF',
    '--color-text-primary': '#17191C',
    '--color-text-secondary': '#5F6268',
    '--color-icon-primary': '#17191C',
    '--color-icon-secondary': '#5F6268',
    '--color-accent': '#17191C',
    '--color-accent-muted': '#F2F2EF',
    '--color-on-accent': '#FFFFFF',
    '--color-text-accent': '#17191C',
    '--color-icon-accent': '#17191C',
    '--color-border': '#E5E5E2',
    '--color-border-emphasized': '#898B90',
    '--color-success': '#28784F',
    '--color-success-muted': '#EAF5EE',
    '--color-text-success': '#28784F',
    '--color-on-success-muted': '#28784F',
    '--color-warning': '#956017',
    '--color-on-warning': '#FFFFFF',
    '--color-warning-muted': '#FBF2DB',
    '--color-text-warning': '#956017',
    '--color-on-warning-muted': '#956017',
    '--color-error': '#B64242',
    '--color-error-muted': '#FBECEC',
    '--color-text-error': '#B64242',
    '--color-on-error-muted': '#B64242',
    '--color-info': '#245ABD',
    '--color-info-muted': '#EDF3FD',
    '--color-text-info': '#245ABD',
    '--color-on-info-muted': '#245ABD',
    '--focus-outline-color': '#2F6FE5',
    '--text-body-size': '16px',
    '--text-body-leading': '1.6',
    '--text-code-size': '13px',
    '--text-code-leading': '1.6',
    '--text-heading-1-size': '28px',
    '--text-heading-1-weight': 'var(--font-weight-medium)',
    '--text-heading-2-weight': 'var(--font-weight-medium)',
    '--text-heading-3-weight': 'var(--font-weight-medium)',
    '--text-display-1-size': 'clamp(48px, 7vw, 96px)',
    '--text-display-1-leading': '1.02',
    '--text-display-2-size': 'clamp(32px, 4vw, 56px)',
    '--text-display-2-leading': '1.1',
    '--text-display-3-size': 'clamp(32px, 4vw, 56px)',
    '--text-display-3-leading': '1.1',
  },
  localTokens: {
    '--editorial-display': 'Newsreader, Georgia, serif',
    '--editorial-content': '720px',
    '--editorial-container': '1280px',
    '--editorial-rail': '320px',
    '--workspace-content': '1040px',
    '--workspace-composer': '760px',
    '--workspace-source': '960px',
    '--editorial-peach': '#FBE1D1',
    '--editorial-blue': '#D3E3FC',
    '--editorial-sage': '#DCEBDD',
    '--editorial-lilac': '#E9E2F4',
    '--editorial-warm': '#FFF8F3',
    '--editorial-shadow': '0 4px 16px rgb(23 25 28 / 7%)',
    '--landing-content': '1280px',
    '--landing-copy': '760px',
    '--landing-float-card': '184px',
    '--landing-preview': '640px',
    '--landing-sidebar': '160px',
    '--landing-demo-copy': '280px',
    '--landing-trust-copy': '240px',
    '--landing-trust-controls': '240px',
    '--landing-trust-code': '360px',
    '--landing-capability-height': '320px',
    '--landing-icon-surface': '40px',
    '--landing-chart': '76px',
    '--landing-bar-1': '24px',
    '--landing-bar-2': '32px',
    '--landing-bar-3': '40px',
    '--landing-bar-4': '48px',
    '--landing-bar-5': '57px',
    '--landing-bar-6': '66px',
    '--editorial-gradient': 'radial-gradient(ellipse at 15% 15%, #D3E3FC 0%, transparent 55%), radial-gradient(ellipse at 85% 60%, #FBE1D1 0%, transparent 55%), #FAFAF8',
  },
  components: {
    'app-shell': {
      base: {
        backgroundColor: 'var(--color-background-body)',
      },
    },
    'app-shell-header': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
        borderBottom: '1px solid var(--color-border)',
      },
    },
    'app-shell-sidenav': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
        borderRight: '1px solid var(--color-border)',
      },
    },
    'top-nav': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
      },
    },
    'top-nav-heading': {
      base: {
        fontWeight: 'var(--font-weight-semibold)',
      },
    },
    'side-nav': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
      },
    },
    'side-nav-heading': {
      base: {
        borderBottom: '1px solid var(--color-border)',
      },
    },
    'side-nav-item': {
      base: {
        borderRadius: 'var(--radius-element)',
        transition: 'background-color var(--duration-fast), transform var(--duration-fast)',
      },
      selected: {
        backgroundColor: 'var(--editorial-blue)',
        color: 'var(--color-text-primary)',
      },
    },
    button: {
      base: {
        borderRadius: 'var(--radius-full)',
        fontWeight: 'var(--font-weight-semibold)',
        transition: 'transform var(--duration-fast), box-shadow var(--duration-fast), background-color var(--duration-fast)',
      },
      'variant:primary': {
        backgroundColor: 'var(--color-accent)',
        color: 'var(--color-on-accent)',
        boxShadow: 'none',
      },
      'variant:secondary': {
        backgroundColor: 'var(--color-background-surface)',
        borderColor: 'var(--color-border)',
        boxShadow: 'none',
      },
      'variant:ghost': {
        borderRadius: 'var(--radius-full)',
      },
    },
    card: {
      base: {
        padding: 'var(--spacing-4)',
        backgroundColor: 'var(--color-background-card)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
        boxShadow: 'none',
      },
    },
    heading: {
      'type:display-1': {fontFamily: 'var(--editorial-display)', fontWeight: '400', letterSpacing: '-0.03em'},
      'type:display-2': {fontFamily: 'var(--editorial-display)', fontWeight: '400', letterSpacing: '-0.03em'},
      'type:display-3': {fontFamily: 'var(--editorial-display)', fontWeight: '400', letterSpacing: '-0.03em'},
    },
    section: {
      base: {
        padding: 'var(--spacing-4)',
      },
      'variant:atmosphere': {background: 'var(--editorial-gradient)'},
      'variant:peach': {backgroundColor: 'var(--editorial-peach)'},
      'variant:sage': {backgroundColor: 'var(--editorial-sage)'},
      'variant:blue': {backgroundColor: 'var(--editorial-blue)'},
      'variant:lilac': {backgroundColor: 'var(--editorial-lilac)'},
      'variant:warm': {backgroundColor: 'var(--editorial-warm)'},
    },
    'file-input': {
      'mode:dropzone': {
        backgroundColor: 'var(--editorial-blue)',
        borderColor: 'var(--color-border-emphasized)',
        borderRadius: 'var(--radius-container)',
      },
    },
    'chat-composer': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-page)',
        boxShadow: 'var(--editorial-shadow)',
      },
    },
    'chat-send-button': {
      base: {
        backgroundColor: 'var(--color-accent)',
        color: 'var(--color-on-accent)',
        borderRadius: 'var(--radius-full)',
      },
    },
    'segmented-control': {
      base: {
        padding: 'var(--spacing-1)',
        backgroundColor: 'var(--color-background-muted)',
        borderRadius: 'var(--radius-full)',
      },
    },
    'segmented-control-item': {
      selected: {
        backgroundColor: 'var(--color-background-surface)',
        borderRadius: 'var(--radius-full)',
        boxShadow: 'none',
      },
    },
    'banner-frame': {
      base: {
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
        boxShadow: 'none',
      },
    },
    'code-block': {
      base: {
        backgroundColor: 'var(--color-background-muted)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
      },
    },
    'code-block-header': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
        borderBottom: '1px solid var(--color-border)',
      },
    },
    'table-scroll-wrapper': {
      base: {
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
      },
    },
    'table-header': {
      base: {
        backgroundColor: 'var(--editorial-blue)',
      },
    },
    'table-header-cell': {
      base: {
        fontWeight: 'var(--font-weight-semibold)',
      },
    },
    token: {
      base: {
        backgroundColor: 'var(--color-background-muted)',
        borderRadius: 'var(--radius-full)',
      },
    },
    'stepper-frame': {
      base: {
        backgroundColor: 'var(--color-background-surface)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-container)',
        padding: 'var(--spacing-3)',
      },
    },
  },
});
