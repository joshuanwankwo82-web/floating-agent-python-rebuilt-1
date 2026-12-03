/**
 * LightRay.tsx — Skill #22: Light Ray UI (React port)
 *
 * Same semantics as the vanilla port: light layers are pure CSS (ray disc,
 * shafts, sweeps, beacons — transform-only animation); React exists only
 * where attention moves the light. Spotlight cards never re-render during
 * pointer movement — position/opacity go straight to CSS custom properties
 * (the corpus's rule: "the difference between smooth and not").
 */
import {
  createContext, useCallback, useContext, useEffect, useRef, useState,
  type CSSProperties, type ReactNode,
} from 'react';

const REDUCE = '(prefers-reduced-motion: reduce)';
const FINE = '(hover: hover) and (pointer: fine)';

/** Live prefers-reduced-motion subscription. */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(REDUCE);
    const onChange = () => setReduced(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

const LightsContext = createContext<{ off: boolean; toggle: () => void }>({
  off: false,
  toggle: () => {},
});

/** The scene root: room + source glow, owns the manual lights state. */
export function Scene({ children, className = '' }: { children?: ReactNode; className?: string }) {
  const [lightsOff, setLightsOff] = useState(false);
  return (
    <LightsContext.Provider value={{ off: lightsOff, toggle: () => setLightsOff((v) => !v) }}>
      <div className={`lr ${lightsOff ? 'lr-lights-off' : ''} ${className}`.trim()}>
        {children}
      </div>
    </LightsContext.Provider>
  );
}

/** Manual pause for autonomous light (WCAG 2.2.2) — mirrors the media query. */
export function useLightsOff(): boolean {
  return useContext(LightsContext).off;
}

export function LightsToggle() {
  const { off, toggle } = useContext(LightsContext);
  return (
    <button
      type="button"
      className="lr-sweep lr-sweep--ghost"
      aria-pressed={off}
      onClick={toggle}
    >
      Lights: {off ? 'dim' : 'on'}
    </button>
  );
}

/** Law 3: ray disc — repeating-conic rays, radial-masked, rotated via transform. */
export function RayDisc({ fine = true, style }: { fine?: boolean; style?: CSSProperties }) {
  return (
    <div className="lr-rays" aria-hidden="true" style={style}>
      <div className="lr-rays__disc" />
      {fine && <div className="lr-rays__disc lr-rays__disc--fine" />}
    </div>
  );
}

/** Static diagonal shafts from the source direction (blur paid once, static). */
export function Beams() {
  return (
    <div className="lr-beams" aria-hidden="true">
      <div className="lr-beams__shaft" />
      <div className="lr-beams__shaft" />
      <div className="lr-beams__shaft" />
    </div>
  );
}

export interface SpotlightCardProps {
  children?: ReactNode;
  className?: string;
  /** Spotlight diameter in px. Default: 320 */
  size?: number;
  /** Render the lit border seam. Default: true */
  borderGlow?: boolean;
  /** Glow fade duration in ms. Default: 300 */
  duration?: number;
  /** Render without any glow, keeping layout identical. Default: false */
  disabled?: boolean;
}

/**
 * Cursor-tracking spotlight card. No React state during pointer movement:
 * clientX/Y are written straight to --lr-mx/--lr-my on the DOM node, and
 * opacity to --lr-o — position FIRST, then light up (otherwise the glow
 * appears for one frame at the last position — corpus rule). Touch is
 * gated off: on a phone the glow would light on tap and sit there.
 */
export function SpotlightCard({
  children, className = '', size = 320, borderGlow = true,
  duration = 300, disabled = false,
}: SpotlightCardProps) {
  const ref = useRef<HTMLDivElement>(null);

  const place = useCallback((el: HTMLDivElement, clientX: number, clientY: number) => {
    const rect = el.getBoundingClientRect();
    el.style.setProperty('--lr-mx', `${clientX - rect.left}px`);
    el.style.setProperty('--lr-my', `${clientY - rect.top}px`);
  }, []);

  const onPointerMove = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
    if (disabled || !window.matchMedia(FINE).matches || e.pointerType === 'touch') return;
    place(ref.current!, e.clientX, e.clientY);
    ref.current!.style.setProperty('--lr-o', '1');
  }, [disabled, place]);

  const onPointerLeave = useCallback(() => {
    ref.current?.style.setProperty('--lr-o', '0');
  }, []);

  return (
    <div
      ref={ref}
      className={`lr-spot ${className}`.trim()}
      onPointerMove={onPointerMove}
      onPointerLeave={onPointerLeave}
      style={{ '--lr-size': `${size}px`, '--lr-fade': `${duration}ms` } as CSSProperties}
      data-border-glow={borderGlow || undefined}
      data-disabled={disabled || undefined}
    >
      <div className="lr-spot__content">{children}</div>
    </div>
  );
}

/** Shine sweep button: the strip is a transform-only ::after (no layout cost). */
export function SweepButton({
  children, variant = 'gold', pressed, onClick,
}: {
  children?: ReactNode;
  variant?: 'gold' | 'deep' | 'ghost';
  pressed?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      className={`lr-sweep ${variant !== 'gold' ? `lr-sweep--${variant}` : ''}`}
      aria-pressed={pressed}
      onClick={onClick}
    >
      <span style={{ position: 'relative', zIndex: 1 }}>{children}</span>
    </button>
  );
}

/**
 * Beacon: pulse ring at a 2.4s cycle = 0.42 flashes/s — 7× under the WCAG
 * 2.3.1 limit of 3 flashes/s. State also lives in the label text (Law 4).
 */
export function Beacon({ label, live = true }: { label: string; live?: boolean }) {
  const off = useLightsOff();
  return (
    <p className="lr-beacon">
      <span
        className="lr-beacon__dot"
        aria-hidden="true"
        data-live={live && !off}
        style={live && !off ? undefined : { animation: 'none' }}
      />
      <span className="lr-beacon__label">{label}</span>
    </p>
  );
}
