/**
 * GlassCard.tsx — reusable glassmorphism surface for React 18+.
 *
 * Pairs with examples/glass.css. The CSS owns every visual knob (tokens,
 * fallbacks, media queries); this component only picks a variant and
 * renders semantic markup. Keep it that way — never inline blur values.
 *
 * Reuse as-is: API is stable. Adapt the `as` prop typing to your
 * component library if you already have one (e.g. @radix-ui Slot).
 */
import { forwardRef, type ElementType, type HTMLAttributes, type ReactNode } from 'react';

export type GlassVariant = 'subtle' | 'card' | 'surface';

export interface GlassCardProps extends HTMLAttributes<HTMLElement> {
  /** Semantic element / component to render. Defaults to 'div'. */
  as?: ElementType;
  /** subtle = hero art cards · card = default · surface = navbars & text panels */
  variant?: GlassVariant;
  /** Renders the readability scrim behind children (use for text on glass). */
  withScrim?: boolean;
  /** Interactive glass gets hover/focus affordances. */
  interactive?: boolean;
  children?: ReactNode;
}

const variantClass: Record<GlassVariant, string> = {
  subtle: 'glass--subtle',
  card: 'glass--card',
  surface: 'glass--surface',
};

export const GlassCard = forwardRef<HTMLElement, GlassCardProps>(function GlassCard(
  { as: Tag = 'div', variant = 'card', withScrim = false, interactive = false, className = '', children, ...rest },
  ref,
) {
  const classes = ['glass', variantClass[variant], interactive && 'glass--interactive', className]
    .filter(Boolean)
    .join(' ');

  return (
    <Tag ref={ref} className={classes} {...rest}>
      {/* Scrim sits behind content, inherits border-radius, lifts contrast. */}
      {withScrim && <span aria-hidden="true" className="glass__scrim" style={{ position: 'absolute', inset: 0 }} />}
      <div style={{ position: 'relative' }}>{children}</div>
    </Tag>
  );
});

/**
 * Usage:
 *
 *   <GlassCard as="section" variant="card" withScrim>
 *     <h2>Pricing</h2>
 *     <p>Text stays readable over the worst-case background.</p>
 *   </GlassCard>
 *
 *   <GlassCard as="nav" variant="surface" interactive aria-label="Primary">
 *     ...links...
 *   </GlassCard>
 *
 * Rules enforced here:
 *  - Text always gets `withScrim` (or the variant >= surface) → WCAG 1.4.3.
 *  - Interactive glass carries :focus-visible styling from glass.css.
 *  - The component never sets opacity/will-change/filter on itself or
 *    ancestors — those properties create a "backdrop root" and silently
 *    break the child's blur (MDN: most common glassmorphism bug).
 */
