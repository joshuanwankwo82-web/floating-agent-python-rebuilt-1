/**
 * NeubrutalismUI.tsx — Skill #17: Neubrutalism / Brutalism (React port)
 *
 * State lives in the border and the press transform, never in the shadow
 * alone (forced-colors deletes box-shadow). The press law: hover translates
 * halfway into the shadow, active drops flush — footprint never changes.
 * All text is ink on every fill (measured 5.92–15.33:1); white only on ink.
 */
import { Children, type CSSProperties, type HTMLAttributes, type ReactNode } from 'react';

export type NBFill = 'yellow' | 'red' | 'teal' | 'lilac' | 'paper';

/** The one primitive: 3px ink border + hard offset shadow (blur = 0, always). */
export function NBBox({
  fill = 'paper', children, ...rest
}: HTMLAttributes<HTMLDivElement> & { fill?: NBFill }) {
  return (
    <div className={`nb-box nb-box--${fill}`} {...rest}>{children}</div>
  );
}

export type NBButtonProps = HTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'danger' | 'ghost';
  disabled?: boolean;
};

/**
 * The press law in three states (CSS owns the transforms). `disabled`
 * renders aria-disabled + dashed border — state survives without the shadow.
 */
export function NBButton({
  variant = 'primary', disabled, children, ...rest
}: NBButtonProps) {
  return (
    <button
      type="button"
      className={`nb-btn ${variant === 'primary' ? '' : `nb-btn--${variant}`}`}
      aria-disabled={disabled || undefined}
      disabled={disabled}
      {...rest}
    >
      {children}
    </button>
  );
}

export interface NBCardProps extends HTMLAttributes<HTMLElement> {
  bar: string;
  fill?: 'yellow' | 'red' | 'teal';
}

/** Card with a mono bar strip; the bar's fill carries ink text, always. */
export function NBCard({ bar, fill = 'yellow', children, ...rest }: NBCardProps) {
  return (
    <article className={`nb-box nb-card nb-card--${fill}`} {...rest}>
      <p className="nb-card__bar">{bar}</p>
      {children}
    </article>
  );
}

/** Mono chip on a lilac/red fill — ink text (9.23 / 5.92:1). */
export function NBBadge({
  fill = 'lilac', children, ...rest
}: HTMLAttributes<HTMLSpanElement> & { fill?: 'lilac' | 'red' }) {
  return (
    <span className={`nb-badge ${fill === 'red' ? 'nb-badge--red' : ''}`} {...rest}>
      {children}
    </span>
  );
}

export interface NBFieldProps extends HTMLAttributes<HTMLDivElement> {
  label: string;
  id: string;
  error?: string;
}

/**
 * Flush input + honest error: the message is a real red chip with a word
 * ("Required" — glyph+word discipline), wired via aria-describedby and
 * aria-invalid. The dashed border mirrors the error without color alone.
 */
export function NBField({ label, id, error, ...rest }: NBFieldProps) {
  return (
    <div className="nb-field" {...rest}>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
      />
      {error ? (
        <p className="nb-field__error" id={`${id}-error`}>{error}</p>
      ) : null}
    </div>
  );
}

export interface NBMarqueeProps extends HTMLAttributes<HTMLDivElement> {
  /** Seconds for one full loop — higher is slower. Default: 28 */
  speed?: number;
  /** Pause while the pointer is over the band. Default: true */
  pauseOnHover?: boolean;
}

/**
 * Two-track marquee (corpus Marquee pattern): the wrapper carries the item
 * gap so the seam between tracks is invisible; the duplicate track is
 * aria-hidden AND inert so clones are unreachable to every reader.
 */
export function NBMarquee({
  speed = 28, pauseOnHover = true, children, ...rest
}: NBMarqueeProps) {
  const items = Children.toArray(children);
  return (
    <div
      className={`nb-marquee ${pauseOnHover ? '' : 'nb-marquee--no-hover-pause'}`}
      style={{ '--nb-marquee-dur': `${speed}s` } as CSSProperties}
      {...rest}
    >
      {[0, 1].map((dup) => (
        <div
          key={dup}
          aria-hidden={dup === 1}
          inert={dup === 1}
          className="nb-marquee__track"
        >
          {items.map((child, i) => (
            <div key={i} className="nb-marquee__item">{child}</div>
          ))}
        </div>
      ))}
    </div>
  );
}

/**
 * Usage:
 *   <NBMarquee speed={24}>
 *     <span>FRESH DROP ★</span><span>NO BLUR ★</span> …
 *   </NBMarquee>
 *   <NBCard bar="Best seller" fill="teal"><h3>…</h3><p>…</p></NBCard>
 *   <NBButton variant="danger">Delete stash</NBButton>
 *   <NBField label="Email" id="mail" error="Required" />
 */
