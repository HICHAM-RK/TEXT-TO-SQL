---
name: "Text-to-SQL"
description: "Editorial intelligence design system for a Text-to-SQL AI analytics platform, pairing warm paper surfaces and soft atmospheric pastels with Newsreader serif headlines, Geist UI typography, and Geist Mono SQL."
---

# Text-to-SQL — Design System

**Version:** 1.0 · **Status:** Proposed implementation specification  
**Design direction:** Editorial intelligence · **Theme:** Light-first  
**Primary inspiration:** [Steep](https://steep.app/); secondary references: [Rootly](https://rootly.com/) and [Amplemarket](https://www.amplemarket.com/).

> Make complex data feel approachable. The product should look like a thoughtfully designed analytics tool, not a generic AI chatbot, enterprise dashboard template, or copy of another company's brand.

## 1. Purpose and scope

This document is the visual and interaction source of truth for the Text-to-SQL project. It covers the public landing page, onboarding, natural-language analysis workspace, query results, and supporting database tools. It defines an intended direction, not a description of the current implementation.

The product enables users to connect a supported database, ask questions in natural language, and inspect generated SQL and its results. Charts, explanations, saved insights, validation, and source attribution should appear only where the existing backend supports them. Do not imply that unimplemented features are available.

### Instructions for coding agents

- Inspect the existing repository, routes, UI components, styling system, backend contracts, and dependencies before making changes.
- Preserve existing authentication, database connections, API contracts, query execution, and business logic. Reuse the existing stack; do not migrate frameworks just to follow this document.
- Centralize design tokens; build reusable components before styling individual pages. Do not scatter hard-coded colors, spacing, or typography across components.
- Treat this file as authoritative for visual decisions. If existing constraints conflict with a requirement, document the conflict and choose the smallest compatible adaptation.
- Use real project data and states where available. Any sample dataset or product preview must be clearly identified as illustrative; no fake testimonials, customers, performance claims, or security certifications.
- Do not copy Steep's assets, proprietary fonts, logo, text, or exact page compositions. The goal is an original product with a similar level of craft.
- Do not invent a final product name. Use the project's existing name or the temporary label “Text-to-SQL”.

## 2. Design principles

| Principle | Practical rule |
| --- | --- |
| Quiet simplicity | One dominant task per screen. Remove redundant headings, icons, borders, and controls. |
| Editorial elegance | Expressive serif typography for storytelling; neutral sans-serif for working interfaces. |
| Human-centered AI | Use plain language. Explain results before showing technical internals. |
| Data as visual storytelling | Make real product UI, charts, and tables the hero artwork. |
| Soft sophistication | Warm paper, atmospheric pastel fields, restrained shadows, and careful spacing. |
| Transparent intelligence | Make generated SQL, result provenance, execution status, and limitations accessible. |
| Accessibility by default | Prioritize legibility, keyboard navigation, clear focus, and non-color status indicators. |

## 3. Visual identity and tokens

### 3.1 Brand and surface colors

| Token | Value | Usage |
| --- | --- | --- |
| `ink` | `#17191C` | Primary text, primary actions, wordmark |
| `paper` | `#FAFAF8` | Landing canvas, quiet application backgrounds |
| `white` | `#FFFFFF` | Cards, editors, primary workspace |
| `stone` | `#F2F2EF` | Secondary surfaces, neutral hover and selection |
| `muted-foreground` | `#62656B` | Secondary text |
| `border` | `#E5E5E2` | Decorative borders and separators |
| `border-control` | `#898B90` | Control boundary when required for contrast |
| `primary-hover` | `#34363A` | Primary button hover |
| `primary-active` | `#08090A` | Primary button pressed |

The application should be predominantly white and neutral; color is intentional rather than a permanent backdrop for every component. Do not default to saturated AI purple or blue.

### 3.2 Expressive colors

| Token | Value | Usage |
| --- | --- | --- |
| `peach` | `#FBE1D1` | Human-centered feature stories, comparison cards |
| `powder-blue` | `#D3E3FC` | Analysis, trends, product previews |
| `sage` | `#DCEBDD` | Discovery, progress, connection stories |
| `butter` | `#F6EDCF` | Trust and educational sections |
| `lilac` | `#E9E2F4` | Selected editorial sections and final CTA |
| `rose` | `#F4DDE0` | Occasional categorical accent |

Use ink-colored text on pastels. Avoid assigning semantic meaning to a decorative pastel alone. Use at most one or two accent families in a single composition.

### 3.3 Semantic colors

| Meaning | Foreground | Background |
| --- | --- | --- |
| Success | `#28784F` | `#EAF5EE` |
| Warning | `#956017` | `#FBF2DB` |
| Error | `#B64242` | `#FBECEC` |
| Information | `#245ABD` | `#EDF3FD` |
| Focus | `#2F6FE5` | Transparent |

Information text uses a slightly darker blue than the original visual proposal to improve normal-text contrast. Always pair a status color with text or an icon. Do not use pale borders as the only indication of an interactive control; check contrast in the actual interface.

### 3.4 Signature gradient

Layer broad powder-blue and peach radial gradients on warm paper. Optionally add a subtle, low-opacity grain texture to marketing artwork, never to form controls or long-form reading areas. Keep sufficient contrast behind text. Avoid vivid multi-color mesh gradients and constant gradient animation.

Use this treatment for the hero, onboarding illustration, selected marketing sections, and final CTA. Keep the working application quiet and nearly flat.

### 3.5 Reference CSS

Adapt this to the existing styling framework (CSS variables, Tailwind theme, or equivalent). This is a reference token contract, not a requirement to replace the current CSS architecture.

```css
:root {
  color-scheme: light;
  --color-ink: #17191C;
  --color-paper: #FAFAF8;
  --color-white: #FFFFFF;
  --color-stone: #F2F2EF;
  --color-peach: #FBE1D1;
  --color-blue: #D3E3FC;
  --color-sage: #DCEBDD;
  --color-butter: #F6EDCF;
  --color-lilac: #E9E2F4;
  --color-rose: #F4DDE0;

  --background: var(--color-paper);
  --foreground: var(--color-ink);
  --card: var(--color-white);
  --muted: var(--color-stone);
  --muted-foreground: #62656B;
  --border: #E5E5E2;
  --border-control: #898B90;
  --primary: var(--color-ink);
  --primary-foreground: #FFFFFF;
  --primary-hover: #34363A;
  --primary-active: #08090A;
  --success: #28784F;
  --success-surface: #EAF5EE;
  --warning: #956017;
  --warning-surface: #FBF2DB;
  --error: #B64242;
  --error-surface: #FBECEC;
  --info: #245ABD;
  --info-surface: #EDF3FD;
  --focus: #2F6FE5;

  --font-display: 'Newsreader', Georgia, serif;
  --font-sans: 'Geist', Arial, sans-serif;
  --font-mono: 'Geist Mono', monospace;
  --text-hero: clamp(48px, 7vw, 96px);
  --text-section: clamp(32px, 4vw, 56px);
  --text-feature: clamp(28px, 3vw, 40px);
  --text-body: 16px;
  --text-ui: 14px;
  --text-caption: 12px;
  --text-code: 13px;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-6: 24px;
  --space-8: 32px;
  --space-12: 48px;
  --space-16: 64px;
  --space-24: 96px;
  --space-32: 128px;
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-xl: 20px;
  --radius-full: 9999px;
  --shadow-sm: 0 1px 3px rgb(23 25 28 / 5%);
  --shadow-md: 0 4px 16px rgb(23 25 28 / 7%);
  --shadow-lg: 0 12px 40px rgb(23 25 28 / 10%);

  --container-max: 1280px;
  --content-max: 720px;
  --sidebar-width: 240px;
  --duration-fast: 150ms;
  --duration-normal: 250ms;
  --duration-slow: 500ms;
  --ease-out: cubic-bezier(.2,.75,.3,1);

  --chart-1: #5177AF;
  --chart-2: #C88C68;
  --chart-3: #71977D;
  --chart-4: #9685B2;
  --chart-5: #C1A35D;
  --chart-6: #C17D89;
  --gradient-brand:
    radial-gradient(ellipse at 15% 15%, #D3E3FC 0%, transparent 55%),
    radial-gradient(ellipse at 85% 60%, #FBE1D1 0%, transparent 55%),
    #FAFAF8;
}

:focus-visible {
  outline: 2px solid var(--focus);
  outline-offset: 3px;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: .01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: .01ms !important;
    scroll-behavior: auto !important;
  }
}
```

```yaml
colors:
  ink: "#17191C"
  paper: "#FAFAF8"
  stone: "#F2F2EF"
  muted-foreground: "#62656B"
  border: "#E5E5E2"
  border-control: "#898B90"
  peach: "#FBE1D1"
  powder-blue: "#D3E3FC"
  sage: "#DCEBDD"
  butter: "#F6EDCF"
  lilac: "#E9E2F4"
  rose: "#F4DDE0"
  success: "#28784F"
  success-surface: "#EAF5EE"
  warning: "#956017"
  warning-surface: "#FBF2DB"
  error: "#B64242"
  error-surface: "#FBECEC"
  info: "#245ABD"
  info-surface: "#EDF3FD"
  focus: "#2F6FE5"
  chart-1: "#5177AF"
  chart-2: "#C88C68"
  chart-3: "#71977D"
  chart-4: "#9685B2"
  chart-5: "#C1A35D"
  chart-6: "#C17D89"
  light:
    primary: "#17191C"
    on-primary: "#FFFFFF"
    primary-hover: "#34363A"
    primary-active: "#08090A"
    secondary: "#F2F2EF"
    on-secondary: "#17191C"
    surface: "#FAFAF8"
    on-surface: "#17191C"
    surface-container: "#FFFFFF"
    on-surface-container: "#17191C"
    surface-container-low: "#F2F2EF"
    on-surface-variant: "#62656B"
    outline: "#898B90"
    outline-variant: "#E5E5E2"
```

## 4. Typography

Use [Newsreader](https://fonts.google.com/specimen/Newsreader) for display, [Geist](https://vercel.com/font) for interface text, and Geist Mono for SQL. These are proposed open-source alternatives, not Steep's exact typefaces. Load through the current framework's font pipeline, preferably self-hosted when licensing and implementation allow. Provide fallback fonts and avoid layout shift.

| Role | Family | Desktop size | Weight | Line height |
| --- | --- | --- | --- | --- |
| Hero | Newsreader | 80–96 px | 400 | 0.98–1.08 |
| Section title | Newsreader | 48–56 px | 400 | 1.08–1.15 |
| Feature title | Newsreader | 32–40 px | 400 | 1.15 |
| Application welcome | Newsreader | 36–48 px | 400 | 1.15 |
| Application page heading | Geist | 24–28 px | 500–600 | 1.25 |
| Card title | Geist | 16–18 px | 500–600 | 1.4 |
| Body | Geist | 15–16 px | 400 | 1.6 |
| UI labels | Geist | 13–14 px | 500 | 1.4 |
| Captions | Geist | 12 px | 400 | 1.5 |
| SQL | Geist Mono | 13 px | 400 | 1.6 |

- Serif headlines may use one italic phrase for emphasis; avoid italicizing entire pages.
- Use slightly tight tracking for display headings only (approximately -0.03em).
- Use sentence case for headings, labels, and buttons. Reserve small uppercase for occasional editorial eyebrows.
- Use tabular numerals in metrics, timestamps, and numeric table columns.
- Keep marketing body copy at roughly 45–75 characters per line.

```yaml
typography:
  display-lg:
    fontFamily: "Newsreader"
    fontSize: 80px
    fontWeight: 400
    lineHeight: 84px
    letterSpacing: -2.4px
  display-lg-mobile:
    fontFamily: "Newsreader"
    fontSize: 32px
    fontWeight: 400
    lineHeight: 36px
    letterSpacing: -0.8px
  headline-lg:
    fontFamily: "Newsreader"
    fontSize: 48px
    fontWeight: 400
    lineHeight: 54px
    letterSpacing: -1.4px
  headline-lg-mobile:
    fontFamily: "Newsreader"
    fontSize: 30px
    fontWeight: 400
    lineHeight: 35px
    letterSpacing: -0.6px
  headline-md:
    fontFamily: "Newsreader"
    fontSize: 36px
    fontWeight: 400
    lineHeight: 42px
    letterSpacing: -0.9px
  headline-md-mobile:
    fontFamily: "Newsreader"
    fontSize: 26px
    fontWeight: 400
    lineHeight: 32px
    letterSpacing: -0.4px
  headline-sm:
    fontFamily: "Geist"
    fontSize: 24px
    fontWeight: 500
    lineHeight: 30px
    letterSpacing: -0.3px
  title-lg:
    fontFamily: "Geist"
    fontSize: 18px
    fontWeight: 500
    lineHeight: 25px
    letterSpacing: 0px
  title-md:
    fontFamily: "Geist"
    fontSize: 16px
    fontWeight: 500
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Geist"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 26px
    letterSpacing: 0px
  body-md:
    fontFamily: "Geist"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Geist"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Geist"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Geist"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  code-md:
    fontFamily: "Geist Mono"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
```

## 5. Layout and responsive behavior

Use a 4 px base unit and the spacing scale in §3.5. Do not add arbitrary margins to solve local alignment problems.

| Width | Marketing layout | Application layout |
| --- | --- | --- |
| Below 640 px | 20 px page padding; single-column sections; 48 px hero when space permits | Sidebar becomes drawer; full-width composer; stacked results |
| 640–1023 px | 32 px padding; up to two columns; 64–80 px section gaps | Collapsible sidebar; optional inspector becomes drawer |
| 1024–1279 px | 48 px padding; 12-column conceptual grid; 96 px section gaps | 220–240 px sidebar; fluid content; contextual inspector only when needed |
| 1280 px and above | 64 px padding; maximum content width 1280 px; 96–128 px section gaps | 240 px sidebar; comfortable reading width and wider results where needed |

- Main reading content max width: 720 px; tables and charts can expand beyond it when useful.
- Cards: usually 24 px padding (16 px on mobile), 12 px radius; use 20 px for large editorial panels.
- Application controls: typically 8 px radius; marketing CTAs may use pill radius.
- Common control heights: 36 px compact, 40 px default, 44–48 px touch-friendly.
- Avoid nested cards. Separate content with whitespace first, subtle rules second.
- Avoid horizontal page scrolling. Wide data tables may scroll inside their own labeled container. Ensure drawers and dialogs fit small screens and zoomed layouts.
- Keep the application header simple; show breadcrumbs or page title, current data source, and relevant contextual actions.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 96px
  page-margin: 64px
```

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 12px
  lg: 20px
  full: 9999px
```

## 6. Component system

Build components as reusable primitives with variants, not as one-off screenshots. Use the current component library where possible. [Lucide](https://lucide.dev/) is a suggested consistent icon family: 16, 20, and 24 px; approximately 1.5–2 px stroke.

| Component | Visual treatment | Behavior and required states |
| --- | --- | --- |
| Button | Ink fill / white text for primary; white with border for secondary; text-only tertiary | Default, hover, pressed, focus, disabled, loading; preserve width during loading |
| Icon button | Compact neutral hit area, subtle hover | Accessible name, tooltip if unclear, focus, disabled; generous touch target |
| Input / select | White surface, clear border, 8 px radius, persistent label | Empty, filled, focus, invalid, disabled; inline error associated with field |
| Question composer | White, 12–20 px radius, comfortable multiline input, data-source selector, ink send button | Empty, typing, sending, error; Enter to submit and Shift+Enter for newline if supported; allow cancellation only if supported |
| Card | White or one intentionally selected pastel, restrained border/shadow | Hover only when interactive; avoid making non-clickable cards look clickable |
| Tabs | Underline or simple segmented neutral surface | Active, hover, focus, disabled; keyboard navigation and associated panels |
| Filter chip | Neutral surface, compact label, optional chevron/remove | Selected, cleared, disabled; selection explicit, not color-only |
| Badge | Small, low-emphasis semantic label | Use only for actual status, not every card or heading |
| Data table | Neutral header, subtle row dividers, aligned values | Loading, empty, sort, pagination/scroll, error; accessible headers and sort indicators |
| Chart | Light grid, legible labels, restrained palette | Loading, no data, tooltip, selected series, error; provide table/text alternative |
| SQL block/editor | Monospace, neutral surface, minimal syntax highlighting | View, copy, expand; editing/run only when supported; explicit validation/execution errors |
| Sidebar | Paper or stone surface, 240 px desktop | Active item, collapse, drawer, recent items, keyboard access |
| Dialog / drawer | White, clear title and action hierarchy | Focus management, Escape where appropriate, safe dismiss, loading and error |
| Toast | Compact, readable, not decorative | Announce meaningful updates; do not rely solely on toast for critical errors |
| Skeleton | Soft neutral placeholders matching layout | Avoid layout shift; reduced-motion alternative; not indefinite without explanation |
| Empty state | Concise heading, helpful explanation and one primary action | Separate first-use, no matches, no results, and unavailable states |
| Tooltip | Small neutral or ink surface | Keyboard and pointer access; never hide essential instructions exclusively in tooltip |
| Command palette | Search-led dialog with grouped actions | Optional; only expose actions that exist, with accessible keyboard behavior |

### Example copy

- Primary action: **New analysis** or **Start exploring**.
- Composer placeholder: “Ask anything about your data…”
- Source selector: “Sales database” (demo only; use the actual selected source in production).
- Query success: “Query executed successfully.” Show elapsed time and returned rows only when measured.
- Empty results: “No rows matched your question. Try changing the date range or filters.”
- Query error: “We couldn't run this query.” Offer retry or SQL inspection when supported.
- Missing source: “Connect a data source to start exploring.”

Do not say that AI is thinking or validating specific steps unless the application exposes those steps. Never display fabricated internal reasoning. Show observable status and tool outcomes instead.

## 7. Data visualization

Use white analytical cards and occasional pastel metric surfaces. The following chart accents are intentionally muted:

| Series | Color |
| --- | --- |
| 1 | `#5177AF` |
| 2 | `#C88C68` |
| 3 | `#71977D` |
| 4 | `#9685B2` |
| 5 | `#C1A35D` |
| 6 | `#C17D89` |

- Choose charts based on result structure: KPI for one meaningful scalar, line for trends, bar for categorical comparisons, table for exact values or unsuitable chart data.
- Label units, time range, and aggregations. Use a zero baseline for ordinary bar charts; avoid misleading axes.
- Use 1.5–2.5 px line strokes, small rounded bar tops, minimal gridlines, and clear legends. Avoid 3D, rainbow palettes, heavy fills, and ornamental gauges.
- Use direct labels, line styles or patterns in addition to colors when distinguishing series. Adjust colors where necessary for actual graphical contrast.
- Preserve numeric precision in tables; format displayed currency and dates consistently with dataset metadata and locale.
- Show nulls and missing values honestly. Do not silently treat missing data as zero.
- For comparative metrics, specify the comparison period and whether the change is absolute or relative.
- Show chart data access or a table alternative. Tooltips should not be the sole means of accessing values.

## 8. Landing page specification

The marketing website should have the premium, editorial character of Steep, with the approachable composition of the supplied Rootly and Amplemarket references. It should not look like a dashboard template presented as a landing page.

### 8.1 Navigation

Use a slim header inside the page container. Existing wordmark on the left; a small set of links (Product, How it works, Resources) in the middle when those destinations exist; a primary CTA on the right. On mobile, use a simple menu or prioritize the primary action. Avoid invented pages or dead navigation links.

### 8.2 Hero

- Warm paper and a wide atmospheric blue/peach gradient; subtle optional grain.
- Centered serif headline, two lines on desktop; one italic phrase. Example: **Your data. / In your own words.**
- Supporting copy: “Ask questions, explore your database and turn raw data into meaningful insights.” Adapt to implemented features.
- Primary CTA: “Start exploring”; secondary CTA: “View demo” only if a genuine demo exists.
- One central, credible product preview below the copy, showing a natural-language question, answer, and chart or result table.
- At most two or three smaller floating analytical components around the preview, carefully placed so they never overlap the headline or controls.
- Floating components are decorative on mobile or collapse into the product preview. Avoid a busy wall of screenshots.

### 8.3 Page sequence

| Section | Composition and content |
| --- | --- |
| Hero | Headline, supporting copy, CTA, atmospheric artwork and product preview |
| Product introduction | Concise product promise and supported database integration logos (only confirmed integrations) |
| Core capabilities | Three editorial blocks: ask naturally, explore visually, understand confidently; feature-specific UI fragments |
| Interactive demonstration | One sample question progressing into generated SQL, results, and a business explanation, where supported |
| How it works | Three numbered steps: connect → ask → explore |
| Trust and transparency | Actual read-only behavior, SQL inspection, validation, provenance or safeguards; no unsupported claims |
| Final CTA | Large serif message on a soft gradient, one main action |
| Footer | Wordmark, valid navigation, documentation/repository links if public, project information |

Use asymmetric editorial layouts and varied scale rather than repeating identical bento grids. Alternate neutral surfaces and restrained pastel feature backgrounds; a dark section is optional, not mandatory. Do not add invented client logos or testimonials.

## 9. Application specification

Use the same fonts and tokens, with substantially less decoration. Keep the application calm and focused, allowing users to move between questions, results, and technical detail without losing their current context.

### 9.1 Navigation and shell

Suggested navigation, subject to existing routes: Home / New analysis, Data sources, Saved insights, Query history, Settings. Hide or omit unavailable destinations. A schema explorer or SQL workspace may be a route or contextual panel, depending on the current architecture. Prefer one main workspace over a permanent three-column cockpit.

### 9.2 Home / new analysis

- Center a generous question composer under the serif welcome heading “What would you like to understand?”
- Make the active data source visible and changeable when multiple connections exist.
- Show up to three small suggested-question cards using powder blue, sage, and peach. Suggestions must be appropriate for the selected schema or clearly labeled sample data.
- Show recent analyses only when history exists. Avoid placeholder dashboard metrics unrelated to the connected data.
- If no source is connected, replace the active composer with a clear onboarding path or disable submission with an explanation.

### 9.3 AI analysis / results

Display the user's question and then the response in this hierarchy:

1. Plain-language answer or an honest explanation that no answer is available.
2. Relevant KPIs and visualization when the result supports them.
3. Result table or expandable data preview.
4. Generated SQL, database source and available execution metadata, accessible on demand.
5. Suggested follow-up or persistent question composer, when conversational context is supported.

Use an editorial reading experience rather than a transcript of repeated chat bubbles. Keep the answer and its evidence together. Show status updates during execution using backend-supported events only. Distinguish a completed answer, partial result, no data, ambiguous question and query failure.

Offer copy SQL, download results, save insight, and rerun actions only if available. Do not auto-execute edited SQL without existing authorization and safety controls. Do not hide errors or replace results with plausible-looking sample data.

### 9.4 Data sources and onboarding

Use simple connection cards showing the actual provider, connection name and current state. Keep credentials within the existing secure flow; never expose passwords or secrets in previews, logs, or UI. Offer a test connection action if implemented. Provide explicit testing, connected, disconnected, invalid credentials, and unavailable states as supported. Explain what access is required without falsely promising read-only access.

### 9.5 Schema explorer

Expandable schemas, tables and columns; search/filter when practical; show data types, keys and known relationships. Keep metadata precise. Distinguish inferred relationships from declared foreign keys when applicable. On smaller screens, use a drawer or separate route.

### 9.6 SQL workspace

Use the existing SQL editor or a lightweight read-only syntax-highlighted block if editing is unavailable. Provide clear copy, validation, execution and result affordances according to actual capabilities. Preserve user edits on failure. Use explicit permissions and safeguards for any execution action; frontend visuals must never bypass backend security.

### 9.7 Query history and saved insights

Use searchable lists or tables rather than a large dashboard. Show actual question, source, timestamp, status and relevant actions. Provide empty and error states. Saved insights should reuse the chart, table and narrative components from analysis results. No fabricated history.

### 9.8 Settings

Group actual preferences and connection management. Use persistent labels, explanatory copy and clear save feedback. Confirm destructive actions when appropriate; do not imply settings exist that are not implemented.

## 10. Motion and interaction

| Interaction | Suggested duration |
| --- | --- |
| Button hover / press | 150 ms |
| Interactive card hover | 180 ms |
| Dropdown | 200 ms |
| Dialog / drawer | 250 ms |
| Page transition, if needed | 300 ms |
| Marketing scroll reveal | 500 ms |
| Optional hero floating elements | 6–8 s cycle |

Use opacity and small translations, not heavy parallax or bouncy motion. Avoid delaying access to content with entrance animations. Keep motion restrained inside the application; respect reduced-motion preferences. Any nonessential auto-animation lasting more than five seconds alongside other content must have a pause/stop/hide mechanism or be disabled. Prefer a static hero composition if that control would clutter the experience.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0.75, 0.3, 1)
  card-hover:
    duration: 180ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0.75, 0.3, 1)
  surface-enter:
    duration: 250ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0.75, 0.3, 1)
  scroll-reveal:
    duration: 500ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0.75, 0.3, 1)
```

## 11. Accessibility and content quality

Target WCAG 2.2 AA; this is a target, not a certification. Verify actual rendered screens.

- Normal text contrast at least 4.5:1; large text at least 3:1; required visual control and graphical information at least 3:1 against adjacent colors.
- Visible keyboard focus, logical tab order, semantic headings and landmarks, a skip link where appropriate, and labels for icon-only controls.
- Aim for 44 × 44 px touch targets when practical; satisfy WCAG 2.2 AA target-size requirements and their applicable exceptions.
- Forms use persistent labels and accessible errors; dialogs manage and restore focus; live status updates are announced without excessive interruption.
- Do not communicate meaning solely through color. Provide chart summaries and data alternatives.
- Validate responsive layouts at 320, 375, 768, 1024 and 1440 px; check zoom/reflow, long questions, large tables, and long identifiers.
- Write concise, human copy. Avoid marketing superlatives, generic AI hype, unexplained technical jargon, and misleading guarantees.

## 12. Technical implementation guidance

The following are options, not mandatory dependencies. Use existing equivalents first:

| Concern | Candidate |
| --- | --- |
| Framework | Existing React/Next.js or other frontend |
| Styling | Existing CSS/Tailwind system, using shared tokens |
| Accessible primitives | Existing component library; shadcn/ui if appropriate |
| Motion | CSS transitions; Motion for justified complex interactions |
| Charts | Existing chart library; Recharts if needed |
| Icons | Lucide or a single existing consistent icon family |
| SQL editing | Existing editor; Monaco only if full editing is needed |
| Tables | Existing table library; TanStack Table if necessary |
| Component documentation | Existing docs; Storybook only if useful and justified |

Suggested organization (adapt to repository conventions):

```text
DESIGN.md
<frontend>/
  styles/
    tokens.css
    globals.css
  components/
    ui/               # buttons, fields, tabs, dialog, etc.
    analytics/        # metric cards, chart, results table, SQL block
    layout/           # app shell, navigation, responsive containers
    marketing/        # hero, product preview, feature sections
```

Avoid building duplicate primitive components or introducing a new dependency where an existing component already satisfies the requirement. Prefer incremental, testable changes.

## 13. Implementation order

- [ ] **Audit:** Identify current stack, routes, API contracts, components, responsive behavior and actual available features. Record differences from this specification.
- [ ] **Foundations:** Add token mappings, fonts, baseline typography, spacing, focus and responsive containers.
- [ ] **Primitives:** Standardize buttons, fields, cards, tabs, status labels, loading, empty and error states.
- [ ] **Analytics:** Build reusable chart, result table, SQL disclosure, metric, and execution-status components using actual data contracts.
- [ ] **Marketing:** Implement the editorial landing page with authentic product previews and valid links.
- [ ] **Application:** Apply the design to the existing analysis flow and supporting screens without changing business logic.
- [ ] **Polish:** Refine layout rhythm, copy, responsive behavior, accessibility and justified motion.
- [ ] **QA:** Run existing build, lint and tests. Capture desktop/mobile screenshots and inspect critical user journeys. Report failures and unresolved limitations.

## 14. Definition of done

A visual implementation is accepted only when:

- [ ] The public page feels like an original premium editorial SaaS site, with serif headlines, warm paper, restrained pastel artwork, generous whitespace and real product UI.
- [ ] The application feels calm, practical and related to the landing page without importing excessive marketing decoration.
- [ ] Components use shared design tokens and predictable states; no unexplained visual drift or generic default template styles.
- [ ] The primary flow works end to end with the existing backend: source selection/connection → question → actual query outcome → results or clear error.
- [ ] SQL and data provenance are discoverable when available, without obscuring the business answer.
- [ ] Empty, loading, partial, error and success states are handled honestly; no fake outputs or inactive controls masquerading as features.
- [ ] Navigation and all exposed actions work; the redesign preserves existing functionality and security boundaries.
- [ ] Responsive views do not overflow, and tables, dialogs and drawers remain usable.
- [ ] Keyboard navigation, focus, contrast, labels, motion preferences and chart alternatives have been checked.
- [ ] Existing build/tests pass, or concrete pre-existing and new failures are reported separately.

## 15. Visual anti-patterns

Do not use generic AI robot artwork, neon purple/blue gradients, excessive glassmorphism, nested cards everywhere, oversized rounded rectangles for ordinary controls, dense dashboards on the landing page, decorative meaningless metrics, identical repeated feature grids, giant icons, inconsistent typography, fake testimonials, or a generic ChatGPT clone.

## 16. Reference and decisions log

- Steep is the primary aesthetic reference; Rootly and Amplemarket inform atmospheric art direction and editorial pacing. These are inspiration, not assets to reproduce.
- Newsreader, Geist, and Geist Mono; the palette; component dimensions; responsive breakpoints; and the light-first strategy are proposed design decisions.
- The existing repository was not inspected when this document was authored. Routes, features, product name, technology choices, and implementation feasibility must be reconciled during the audit phase.
- No formal accessibility audit or visual implementation has been performed. The specification includes accessibility criteria to verify during development.
- The system intentionally does not define a full dark theme; add one only if required, with complete semantic token and contrast testing.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`

