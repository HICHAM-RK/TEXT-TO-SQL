/** Exact values extracted from Stitch landing screen node_417472017853162961.
 * Kept independent of the legacy theme so internal screens retain their styling.
 */
export const stitchTokens = {
  "colors": {
    "ink": "#17191C",
    "paper": "#FAFAF8",
    "stone": "#F2F2EF",
    "muted-foreground": "#62656B",
    "border": "#E5E5E2",
    "border-control": "#898B90",
    "peach": "#FBE1D1",
    "powder-blue": "#D3E3FC",
    "sage": "#DCEBDD",
    "butter": "#F6EDCF",
    "lilac": "#E9E2F4",
    "rose": "#F4DDE0",
    "success": "#28784F",
    "success-surface": "#EAF5EE",
    "warning": "#956017",
    "warning-surface": "#FBF2DB",
    "error": "#B64242",
    "error-surface": "#FBECEC",
    "info": "#245ABD",
    "info-surface": "#EDF3FD",
    "focus": "#2F6FE5",
    "chart-1": "#5177AF",
    "chart-2": "#C88C68",
    "chart-3": "#71977D",
    "chart-4": "#9685B2",
    "chart-5": "#C1A35D",
    "chart-6": "#C17D89",
    "light-primary": "#17191C",
    "light-on-primary": "#FFFFFF",
    "light-primary-hover": "#34363A",
    "light-primary-active": "#08090A",
    "light-secondary": "#F2F2EF",
    "light-on-secondary": "#17191C",
    "light-surface": "#FAFAF8",
    "light-on-surface": "#17191C",
    "light-surface-container": "#FFFFFF",
    "light-on-surface-container": "#17191C",
    "light-surface-container-low": "#F2F2EF",
    "light-on-surface-variant": "#62656B",
    "light-outline": "#898B90",
    "light-outline-variant": "#E5E5E2"
  },
  "borderRadius": {
    "sm": "6px",
    "DEFAULT": "8px",
    "md": "12px",
    "lg": "20px",
    "full": "9999px"
  },
  "spacing": {
    "gutter-xs": "4px",
    "gutter-sm": "8px",
    "gutter-md": "16px",
    "gutter-lg": "24px",
    "gutter-xl": "32px",
    "section": "96px",
    "page-margin": "64px"
  },
  "fontFamily": {
    "display": [
      "\"Newsreader\"",
      "sans-serif"
    ],
    "headline": [
      "\"Newsreader\"",
      "sans-serif"
    ],
    "title": [
      "\"Geist\"",
      "sans-serif"
    ],
    "body": [
      "\"Geist\"",
      "sans-serif"
    ],
    "label": [
      "\"Geist\"",
      "sans-serif"
    ],
    "code": [
      "\"Geist Mono\"",
      "monospace"
    ]
  },
  "fontSize": {
    "display-lg": [
      "80px",
      {
        "lineHeight": "84px",
        "letterSpacing": "-2.4px",
        "fontWeight": "400"
      }
    ],
    "display-lg-mobile": [
      "32px",
      {
        "lineHeight": "36px",
        "letterSpacing": "-0.8px",
        "fontWeight": "400"
      }
    ],
    "headline-lg": [
      "48px",
      {
        "lineHeight": "54px",
        "letterSpacing": "-1.4px",
        "fontWeight": "400"
      }
    ],
    "headline-lg-mobile": [
      "30px",
      {
        "lineHeight": "35px",
        "letterSpacing": "-0.6px",
        "fontWeight": "400"
      }
    ],
    "headline-md": [
      "36px",
      {
        "lineHeight": "42px",
        "letterSpacing": "-0.9px",
        "fontWeight": "400"
      }
    ],
    "headline-md-mobile": [
      "26px",
      {
        "lineHeight": "32px",
        "letterSpacing": "-0.4px",
        "fontWeight": "400"
      }
    ],
    "headline-sm": [
      "24px",
      {
        "lineHeight": "30px",
        "letterSpacing": "-0.3px",
        "fontWeight": "500"
      }
    ],
    "title-lg": [
      "18px",
      {
        "lineHeight": "25px",
        "letterSpacing": "0px",
        "fontWeight": "500"
      }
    ],
    "title-md": [
      "16px",
      {
        "lineHeight": "22px",
        "letterSpacing": "0px",
        "fontWeight": "500"
      }
    ],
    "body-lg": [
      "16px",
      {
        "lineHeight": "26px",
        "letterSpacing": "0px",
        "fontWeight": "400"
      }
    ],
    "body-md": [
      "15px",
      {
        "lineHeight": "24px",
        "letterSpacing": "0px",
        "fontWeight": "400"
      }
    ],
    "label-lg": [
      "14px",
      {
        "lineHeight": "20px",
        "letterSpacing": "0px",
        "fontWeight": "500"
      }
    ],
    "label-md": [
      "13px",
      {
        "lineHeight": "18px",
        "letterSpacing": "0px",
        "fontWeight": "500"
      }
    ],
    "label-sm": [
      "12px",
      {
        "lineHeight": "18px",
        "letterSpacing": "0px",
        "fontWeight": "400"
      }
    ],
    "code-md": [
      "13px",
      {
        "lineHeight": "21px",
        "letterSpacing": "0px",
        "fontWeight": "400"
      }
    ]
  },
  "transitionDuration": {
    "state-change": "150ms",
    "card-hover": "180ms",
    "surface-enter": "250ms",
    "scroll-reveal": "500ms"
  },
  "transitionDelay": {
    "state-change": "0ms",
    "card-hover": "0ms",
    "surface-enter": "0ms",
    "scroll-reveal": "0ms"
  },
  "transitionTimingFunction": {
    "state-change": "cubic-bezier(0.2, 0.75, 0.3, 1)",
    "card-hover": "cubic-bezier(0.2, 0.75, 0.3, 1)",
    "surface-enter": "cubic-bezier(0.2, 0.75, 0.3, 1)",
    "scroll-reveal": "cubic-bezier(0.2, 0.75, 0.3, 1)"
  }
} as const;

export const stitchSurfaces = {
  hero: 'radial-gradient(ellipse 60% 55% at 15% 18%, #D3E3FC 0%, transparent 62%), radial-gradient(ellipse 55% 50% at 88% 22%, #FBE1D1 0%, transparent 60%), radial-gradient(ellipse 45% 40% at 52% 48%, #E9E2F4 0%, transparent 65%), #FAFAF8',
  cta: 'radial-gradient(ellipse 55% 85% at 18% 50%, #E9E2F4 0%, transparent 70%), radial-gradient(ellipse 50% 80% at 50% 35%, #D3E3FC 0%, transparent 70%), radial-gradient(ellipse 55% 85% at 85% 55%, #FBE1D1 0%, transparent 70%), #FAFAF8',
  elevatedShadow: '0 12px 40px rgb(23 25 28 / 10%)',
  insetShadow: '0 4px 16px rgb(23 25 28 / 7%)',
  contentWidth: '1280px',
  previewWidth: '1024px',
  navigationHeight: '56px',
  buttonHeight: '40px',
} as const;
