/**
 * FlatUI.tsx — flat design components with signifiers guaranteed (React 18+).
 *
 * Pairs with examples/flat.css. CSS owns the palette and geometry; these
 * components own the trend's documented wound and its fix: flat removed
 * the 3D cues that signaled clickability (NN/g's "click uncertainty"),
 * so EVERY component here ships its signifier as a required prop or a
 * baked-in style — affordance cannot be flattened away.
 *
 *   - FlatButton: variant is a signed contract; `ghost` is typed as the
 *     WEAK signifier it is (NN/g: avoid; never primary) and renders with
 *     a strengthened 2px compliant border + hover fill if you insist.
 *   - FlatField: visible label REQUIRED (SC 3.3.2); hollow field styling.
 *   - FlatAlert: glyph + word + color — never color alone (SC 1.4.1).
 */
import {
  forwardRef,
  useId,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
} from 'react';

/* ------------------------------------------------------------------ */
/* FlatButton — variants map to measured fills; ghost is a weak form   */
/* ------------------------------------------------------------------ */

export type FlatVariant = 'primary' | 'secondary' | 'danger' | 'ghost';

export interface FlatButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** primary (measured fill) · secondary (strengthened outline) ·
      danger · ghost (WEAK signifier — NN/g: avoid; never the only CTA). */
  variant?: FlatVariant;
  children: ReactNode;
}

const variantClass: Record<FlatVariant, string> = {
  primary: 'btn btn--primary',
  secondary: 'btn btn--secondary',
  danger: 'btn btn--danger',
  ghost: 'btn btn--secondary', // ghost renders AS the strengthened form:
                               // 2px compliant border + hover fill. The
                               // thin-no-fill original is never emitted.
};

export const FlatButton = forwardRef<HTMLButtonElement, FlatButtonProps>(
  function FlatButton({ variant = 'primary', className = '', children, ...rest }, ref) {
    return (
      <button ref={ref} type="button" className={variantClass[variant]} {...rest}>
        {children}
      </button>
    );
  },
);

/* ------------------------------------------------------------------ */
/* FlatField — hollow field, visible persistent label (SC 3.3.2)       */
/* ------------------------------------------------------------------ */

export interface FlatFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'placeholder'> {
  /** Visible, persistent label. REQUIRED. */
  label: string;
  /** Persistent format hint (rendered under the label). */
  hint?: string;
  /** Optional in-field hint; repeats `hint`, at a measured grey. */
  placeholder?: string;
}

export const FlatField = forwardRef<HTMLInputElement, FlatFieldProps>(
  function FlatField({ label, hint, placeholder, id: idProp, className = '', ...rest }, ref) {
    const autoId = useId();
    const id = idProp ?? autoId;
    const hintId = hint ? `${id}-hint` : undefined;
    return (
      <div className={`field ${className}`.trim()}>
        <label htmlFor={id}>{label}</label>
        {hint && (
          <span className="hint" id={hintId}>
            {hint}
          </span>
        )}
        <input ref={ref} id={id} placeholder={placeholder ?? hint} aria-describedby={hintId} {...rest} />
      </div>
    );
  },
);

/* ------------------------------------------------------------------ */
/* FlatAlert — glyph + word + fill: color never works alone (1.4.1)    */
/* ------------------------------------------------------------------ */

export interface FlatAlertProps {
  tone: 'success' | 'warning' | 'danger' | 'info';
  /** The non-color cue, e.g. "✓" — paired with the word in `title`. */
  glyph?: string;
  title: string;
  children: ReactNode;
  /** Announce to AT on insert (only for content that appears
      dynamically — static page alerts don't need role="alert"). */
  live?: boolean;
}

const toneGlyph: Record<FlatAlertProps['tone'], string> = {
  success: '✓',
  warning: '⚠',
  danger: '✕',
  info: 'ℹ',
};

export function FlatAlert({ tone, glyph, title, children, live = false }: FlatAlertProps) {
  return (
    <div
      className={`alert alert--${tone}`}
      role={live ? 'alert' : undefined}
    >
      <span aria-hidden="true">{glyph ?? toneGlyph[tone]}</span>
      <span>
        <strong>{title}</strong>
        {children}
      </span>
    </div>
  );
}

/**
 * Usage — every interactive element announces itself:
 *
 *   <FlatButton variant="primary">Start free trial</FlatButton>
 *   <FlatButton variant="ghost">Secondary way in</FlatButton>  // strengthened
 *   <FlatField label="Email" hint="Format: name@example.com" />
 *   <FlatAlert tone="success" title="Saved">Your changes are live.</FlatAlert>
 *
 * Rules (see SKILL.md): linked text never styled like static text;
 * buttons vaguely look like buttons; fill pairs measured (white on
 * Emerald/Peter River/Alizarin banned); focus rings never removed.
 */
