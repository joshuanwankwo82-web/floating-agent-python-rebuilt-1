/**
 * ClayCard.tsx — claymorphic surface for React 18+.
 *
 * Pairs with examples/clay.css. CSS owns the 3-layer shadow recipe
 * (tokens, variants, media queries); this component maps variants and
 * renders semantic markup. Never inline shadow values — they are
 * hue-matched to the fill via tokens.
 *
 * Reuse as-is: stable API. Adapt the `as` prop typing to your component
 * library if you already have a polymorphic helper.
 *
 * Rules encoded here (see SKILL.md):
 *  - Clay fills carry DARK ink; white text only on --cta (measured 6.29:1).
 *  - The playful press is :active CSS, reduced-motion aware — not JS.
 *  - Decorative clay (--accent pastel fill) never carries body text that
 *    needs AA-large white; it uses ink tokens.
 */
import { forwardRef, type ElementType, type HTMLAttributes, type ReactNode } from 'react';

export type ClayVariant = 'card' | 'button' | 'chip';
export type ClayTone = 'plain' | 'accent' | 'cta';

export interface ClayCardProps extends HTMLAttributes<HTMLElement> {
  /** Semantic element / component to render. Defaults to 'div'. */
  as?: ElementType;
  /** card = default · button = smaller depth · chip = pill */
  variant?: ClayVariant;
  /** plain = ink text · accent = pastel clay · cta = accent fill + white text */
  tone?: ClayTone;
  /** Enables hover-lift + press-squash transitions. */
  interactive?: boolean;
  children?: ReactNode;
}

const variantClass: Record<ClayVariant, string> = {
  card: 'clay--card',
  button: 'clay--button',
  chip: 'clay--chip',
};

const toneClass: Record<ClayTone, string | null> = {
  plain: null,
  accent: 'clay--accent',
  cta: 'clay--button--cta',
};

export const ClayCard = forwardRef<HTMLElement, ClayCardProps>(function ClayCard(
  { as: Tag = 'div', variant = 'card', tone = 'plain', interactive = false, className = '', children, ...rest },
  ref,
) {
  const classes = [
    'clay',
    variantClass[variant],
    toneClass[tone],
    interactive && 'clay--interactive',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <Tag ref={ref} className={classes} {...rest}>
      {children}
    </Tag>
  );
});

/**
 * Usage:
 *
 *   <ClayCard as="section" variant="card">
 *     <h2>Welcome back</h2>
 *     <p>Dark ink on clay — always measured, never white-on-pastel.</p>
 *   </ClayCard>
 *
 *   <ClayCard as="button" variant="button" tone="cta" interactive
 *             type="button">
 *     Get started
 *   </ClayCard>
 *
 * Notes:
 *  - The squash-on-press is pure CSS (:active in clay.css); MDN confirms
 *    shadow lists interpolate when inset structure matches on both ends.
 *  - No @supports gate exists in this style: box-shadow + border-radius
 *    are Baseline everywhere (IE9+), zero GPU cost — the most portable
 *    of the -morphism family.
 */
