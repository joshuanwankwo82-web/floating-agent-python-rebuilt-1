/**
 * HolographicUI.tsx — Skill #15: Holographic / Iridescent UI (React port)
 *
 * Data flow: pointer position → CSS custom properties (--holo-rx/-ry/-gx/-gy)
 * written straight to the element. No per-frame setState — the tilt loop
 * never re-renders React. Decoration lives in aria-hidden layers; every
 * string a screen reader needs stays in the normal DOM.
 */
import {
  useCallback, useEffect, useRef, useState,
  type HTMLAttributes, type ReactNode,
} from 'react';

/** Corpus CHROMATIC_PALETTE — all five stops measured ≥ 4.5:1 on #06030c. */
export const CHROMATIC = ['#60a5fa', '#22d3ee', '#f472b6', '#fb7185', '#fbbf24'];

/** Live prefers-reduced-motion (follows OS changes mid-session). */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setReduced(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

/** Live hover-capability: holo tilt is pointer decoration — skip touch. */
export function useHoverCapable(): boolean {
  const [capable, setCapable] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(hover: hover) and (pointer: fine)');
    const onChange = () => setCapable(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return capable;
}

export interface HoloCardProps extends HTMLAttributes<HTMLDivElement> {
  /** Pointer swing in degrees, center → card edge. Default: 14 */
  max?: number;
  /** Render the pointer glare layer. Default: true */
  glare?: boolean;
}

/**
 * Collectible holo card: conic foil + sheen inside the art plane, glare at
 * z-index 1, text plate at z-index 3 ABOVE the glare (the glare law).
 * Passes decoration as children; the plate is part of the card's content.
 */
export function HoloCard({
  max = 14, glare = true, children, ...rest
}: HoloCardProps) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();
  const canHover = useHoverCapable();
  const enabled = !reduced && canHover;

  const onMove = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
    const el = ref.current;
    if (!el || !enabled) return;
    const r = el.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width;
    const py = (e.clientY - r.top) / r.height;
    // Direct var writes: no state, no re-render at pointer rate.
    el.style.setProperty('--holo-ry', `${((px - 0.5) * 2 * max).toFixed(2)}deg`);
    el.style.setProperty('--holo-rx', `${((0.5 - py) * 2 * max).toFixed(2)}deg`);
    el.style.setProperty('--holo-gx', `${(px * 100).toFixed(1)}%`);
    el.style.setProperty('--holo-gy', `${(py * 100).toFixed(1)}%`);
    el.classList.add('is-live');
  }, [enabled, max]);

  const onLeave = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    el.classList.remove('is-live');
    el.style.setProperty('--holo-rx', '0deg');
    el.style.setProperty('--holo-ry', '0deg');
    el.style.setProperty('--holo-gx', '50%');
    el.style.setProperty('--holo-gy', '50%');
  }, []);

  return (
    <div
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      className="hol__card hol__tilt"
      {...rest}
    >
      {children}
      {glare && enabled ? <div className="hol__glare" aria-hidden="true" /> : null}
    </div>
  );
}

export interface HoloStageProps extends HTMLAttributes<HTMLElement> {
  /** Accessible name for the toggle control. */
  label: string;
}

/**
 * Full-bleed stage: veiled foil + sheen + grain behind a content plane.
 * Owns the Pause-drift toggle (WCAG 2.3.3 "motion from animation" control);
 * one derived flag drives every ambient layer via `.is-paused`.
 */
export function HoloStage({ label, children, ...rest }: HoloStageProps) {
  const reduced = usePrefersReducedMotion();
  const [userPaused, setUserPaused] = useState(false);
  const drifting = !reduced && !userPaused;

  return (
    <section
      className={`hol ${drifting ? 'is-drifting' : 'is-paused'}`}
      {...rest}
    >
      <div className="hol__foil hol__foil--veiled" aria-hidden="true" />
      <div className="hol__sheen" aria-hidden="true" />
      <div className="hol__grain" aria-hidden="true" />
      <div className="hol__stage-content">{children}</div>
      <button
        type="button"
        className="hol__btn hol__btn--ghost"
        aria-pressed={!drifting}
        onClick={() => setUserPaused((p) => !p)}
      >
        {drifting ? `Pause ${label}` : `Resume ${label}`}
      </button>
    </section>
  );
}

/** Static glass panel over the spectrum — the only place body text lives. */
export function HoloPanel({ children, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className="hol__panel" {...rest}>{children}</div>;
}

/**
 * Gradient-clipped headline over the measured chroma palette. Fallback ink
 * ships in CSS before the @supports block; the text node itself is real.
 */
export function HoloHeadline({ children, ...rest }: HTMLAttributes<HTMLHeadingElement>) {
  return <h1 className="hol__headline" {...rest}>{children}</h1>;
}

/** One highlight band sweeping muted copy (corpus text-shimmer pattern). */
export function HoloShimmer({
  children, ...rest
}: HTMLAttributes<HTMLSpanElement>) {
  return <span className="hol__shimmer" {...rest}>{children}</span>;
}

/**
 * Usage:
 *   <HoloStage label="drift">
 *     <HoloPanel>
 *       <HoloHeadline>Prism merch drop</HoloHeadline>
 *       <p>… <HoloShimmer>limited foil run</HoloShimmer> …</p>
 *     </HoloPanel>
 *     <HoloCard style={{ width: 270, aspectRatio: '5 / 7' }}>
 *       <div className="hol__foil" aria-hidden="true" />
 *       <div className="hol__sheen" aria-hidden="true" />
 *       <div className="hol__plate"><h3>Nebula Drifter</h3></div>
 *     </HoloCard>
 *   </HoloStage>
 */
