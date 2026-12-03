/**
 * MinimalUI.tsx — typography-first minimalism for React 18+.
 *
 * Pairs with examples/minimal.css. CSS owns the whitespace/type system;
 * these components own the trend's accessibility core: the four classic
 * "aesthetic decisions with an accessibility cost nobody priced"
 * (Codefronts) are made UNEXPRESSABLE at the type level —
 *
 *   1. low-contrast secondary text  -> tokens ship measured greys only
 *   2. icon-only button, no name    -> IconButton REQUIRES `label`
 *   3. placeholder as the label     -> TextField REQUIRES visible `label`
 *   4. 32px targets                 -> min 44px baked into both
 *
 * W3C nuance (SC 3.3.2, verified): an aria-label alone can pass 4.1.2
 * Name/Role/Value and STILL fail 3.3.2 Labels or Instructions — labels
 * must be persistently available to all users. Hence the visible label
 * is required, and aria-label is only a fallback safety net.
 */
import {
  forwardRef,
  useId,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
} from 'react';

/* ------------------------------------------------------------------ */
/* TextField — the label IS the design; the placeholder is only a hint */
/* ------------------------------------------------------------------ */

export interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'placeholder'> {
  /** Visible, persistent label. REQUIRED by design (SC 3.3.2). */
  label: string;
  /** Format hint, e.g. "dd/mm/yyyy". Rendered persistently, NOT
      delegated to the placeholder (which disappears on input). */
  hint?: string;
  /** Format hint shown inside the empty field. A repeat of `hint`,
      never a substitute for it. */
  placeholder?: string;
}

export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(
  function TextField({ label, hint, placeholder, id: idProp, className = '', ...rest }, ref) {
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
        <input
          ref={ref}
          id={id}
          placeholder={placeholder ?? hint} // hint again, at a measured grey
          aria-describedby={hintId}
          {...rest}
        />
      </div>
    );
  },
);

/* ------------------------------------------------------------------ */
/* IconButton — icon-only is fine; NAMELESS icon-only is not (SC 4.1.2) */
/* ------------------------------------------------------------------ */

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Accessible name AND visible tooltip text. REQUIRED — omitting it
      is a TypeScript error, which is the point. */
  label: string;
  children: ReactNode; // the icon
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(
  function IconButton({ label, children, className = '', ...rest }, ref) {
    return (
      <button
        ref={ref}
        type="button"
        className={`icon-btn ${className}`.trim()}
        data-tip={label}
        aria-label={label} // 4.1.2 name — the tooltip is the visible bonus
        {...rest}
      >
        {children}
      </button>
    );
  },
);

/* ------------------------------------------------------------------ */
/* Section — whitespace as structure: alternating planes + one stack    */
/* ------------------------------------------------------------------ */

export interface SectionProps {
  /** Alternates the background plane (layering without lines). */
  alt?: boolean;
  title: string;
  children: ReactNode;
}

export function Section({ alt = false, title, children }: SectionProps) {
  return (
    <section className={alt ? 'section section--alt' : 'section'}>
      <div className="wrap stack-lg">
        <h2>{title}</h2>
        <div className="stack">{children}</div>
      </div>
    </section>
  );
}

/**
 * Usage — every string has a measured home:
 *
 *   <Section title="Create your account">
 *     <p className="measure muted">
 *       Secondary text ships in the AAA grey (#595959, 7.0:1) — never
 *       the #999999 screenshot grey (2.85:1).
 *     </p>
 *     <TextField label="Email" hint="Format: name@example.com" />
 *     <IconButton label="Delete draft"><TrashIcon /></IconButton>
 *   </Section>
 *
 * Rules (see SKILL.md): remove the unnecessary, never the necessary;
 * hierarchy by size/weight/position — not by making things disappear.
 */
