/**
 * SoftButton.tsx — neumorphic control for React 18+.
 *
 * Pairs with examples/soft-ui.css. CSS owns the shadows (tokens, variants,
 * media queries); this component owns semantics and state pairing.
 *
 * Reuse as-is: stable API. Adapt the `as` prop typing if your library
 * already has a Slot/polymorphic helper.
 *
 * Non-negotiable rules encoded here (see SKILL.md):
 *  1. Interactive neumorphic elements ALWAYS render with `boundary` —
 *     shadow-only boundaries fail WCAG 2.2 SC 1.4.11 (shadows are
 *     "subsumed into the adjacent color" per the spec).
 *  2. Toggle state changes pair the shadow swap with a color/icon change
 *     (`--active` accent class), never shadow-only feedback.
 *  3. Focus ring comes from CSS (:focus-visible) — never removed.
 */
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';

export type SoftVariant = 'raised' | 'flat' | 'concave' | 'convex';

export interface SoftButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Extrusion style. Default 'raised'. */
  variant?: SoftVariant;
  /** Sustained pressed/welled state (e.g. active toggle). Uses accent fill. */
  pressed?: boolean;
  /** Show icon + label; icons must never be the only signal. */
  children: ReactNode;
}

const variantClass: Record<SoftVariant, string> = {
  raised: 'soft-ui--raised',
  flat: 'soft-ui--flat',
  concave: 'soft-ui--concave',
  convex: 'soft-ui--convex',
};

export const SoftButton = forwardRef<HTMLButtonElement, SoftButtonProps>(function SoftButton(
  { variant = 'raised', pressed = false, className = '', children, ...rest },
  ref,
) {
  const classes = [
    'soft-ui',
    variantClass[variant],
    'soft-ui--boundary', // compliant edge — keep on every interactive element
    pressed && 'soft-ui--active', // accent + color change paired with state
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <button ref={ref} type="button" aria-pressed={pressed} className={classes} {...rest}>
      {children}
    </button>
  );
});

/**
 * Usage:
 *
 *   <SoftButton variant="raised" pressed={isOn} onClick={() => setIsOn(!isOn)}>
 *     <Icon name="play" /> <span>Play</span>
 *   </SoftButton>
 *
 * Notes:
 *  - The raised -> pressed visual swap on :active is handled in CSS
 *    (.soft-ui--raised:active). Browsers skip shadow-list interpolation when
 *    the inset keyword mismatches (MDN, box-shadow/Interpolation), so the
 *    press reads instantly — do NOT add long transitions to fake softness.
 *  - Inputs/wells use the CSS class `soft-ui--pressed` directly.
 *  - This component never sets box-shadow, background, or filter inline.
 */
