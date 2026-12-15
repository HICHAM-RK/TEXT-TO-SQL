import type {CSSProperties, ReactNode} from 'react';
import {Section} from '@astryxdesign/core/Section';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Icon} from '@astryxdesign/core/Icon';
import {ArrowUpRight} from 'lucide-react';
import {stitchTokens} from './tokens';

export function StitchBrand({iconOnly = false}: {iconOnly?: boolean}) {
  return <HStack gap={2} vAlign="center" hAlign={iconOnly ? 'center' : undefined}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" aria-hidden="true" style={{width: 'var(--stitch-space-20)', height: 'var(--stitch-space-20)', flexShrink: 0}}><circle cx="12" cy="12" r="9.5" /><path d="M7 13.5l2.8-3 2.7 3L16.5 9.5" strokeLinecap="round" strokeLinejoin="round" /></svg>{!iconOnly && <Text weight="medium">Text-to-SQL</Text>}</HStack>;
}

export function StitchWindowDots() {
  return <HStack gap={1.5} aria-hidden="true">{['error', 'warning', 'success'].map(tone => <VStack key={tone} style={{width: 'var(--stitch-status-dot)', height: 'var(--stitch-status-dot)', borderRadius: 'var(--radius-full)', background: `var(--stitch-${tone})`, opacity: tone === 'warning' ? 0.7 : 0.8}} />)}</HStack>;
}

/** Contained visual surfaces must not inherit Section's nested edge-to-edge behavior. */
export function StitchSurface({children, padding = 0, style, ...props}: {
  children?: ReactNode; padding?: number; style?: CSSProperties; width?: string;
  height?: string; maxWidth?: string; 'aria-label'?: string;
}) {
  return <VStack gap={0} {...props} style={{padding: padding === 0 ? 0 : `var(--spacing-${padding})`, minWidth: 0, ...style}}>{children}</VStack>;
}

export function StitchRegion({children, id, style}: {
  children: ReactNode; id?: string; style?: CSSProperties;
}) {
  return <Section id={id} variant="transparent" padding={0} width="100%"
    maxWidth="var(--stitch-content)"
    style={{marginInline: 'auto', paddingInline: 'var(--stitch-page-margin)', ...style}}>
    {children}
  </Section>;
}

type TypographyToken = keyof typeof stitchTokens.fontSize;
function stitchTypography(token: TypographyToken): CSSProperties {
  const [fontSize, metrics] = stitchTokens.fontSize[token];
  return {fontSize, ...metrics};
}

export function StitchHeading({children, level = 2, mobile = false, centered = false, compact = false}: {
  children: ReactNode; level?: 1 | 2 | 3; mobile?: boolean; centered?: boolean; compact?: boolean;
}) {
  const token = level === 1
    ? mobile ? 'display-lg-mobile' : 'display-lg'
    : level === 2
      ? mobile ? 'headline-lg-mobile' : 'headline-lg'
      : 'headline-md-mobile';
  return <Heading level={level} justify={centered ? 'center' : 'start'}
    style={{...stitchTypography(compact ? 'headline-md-mobile' : token), fontFamily: 'var(--font-family-heading)', margin: 0}}>
    {children}
  </Heading>;
}

export function StitchText({children, token = 'body-md', centered = false}: {
  children: ReactNode; token?: TypographyToken; centered?: boolean;
}) {
  return <Text as="p" color="secondary" justify={centered ? 'center' : 'start'}
    style={{...stitchTypography(token), margin: 0}}>{children}</Text>;
}

/** Local section navigation must not mutate App's hash route state. */
export function StitchAction({label, secondary = false, target = secondary ? 'demo' : 'ask', compact = false, href, external = false}: {
  label: string; target?: string; secondary?: boolean; compact?: boolean; href?: string; external?: boolean;
}) {
  const destination = href ?? `#${target}`;
  return <Button label={label} href={destination} target={external ? '_blank' : undefined} rel={external ? 'noreferrer' : undefined} variant={secondary ? 'ghost' : 'primary'}
    endContent={secondary ? undefined : <Icon icon={ArrowUpRight} size="sm" />}
    onClick={event => {
      if (href) return;
      const section = document.getElementById(target);
      if (!section) return;
      event.preventDefault();
      section.scrollIntoView({behavior: 'auto', block: 'start'});
    }}
    style={{height: compact ? 'var(--stitch-space-24)' : 'var(--stitch-button-height)', borderRadius: compact ? 0 : 'var(--radius-full)',
      paddingInline: compact ? 0 : 'var(--stitch-button-padding)', justifyContent: compact ? 'flex-start' : 'center',
      ...stitchTypography(compact ? 'label-sm' : 'label-lg')}} />;
}
