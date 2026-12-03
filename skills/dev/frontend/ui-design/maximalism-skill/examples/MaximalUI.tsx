/**
 * MaximalUI.tsx — maximalist marquee + plates for React 18+.
 *
 * Pairs with examples/maximal.css. CSS owns the clash system (tokens,
 * plates, shadows, patterns); these components own the ONE piece of
 * behavior the trend cannot ship without: WCAG 2.2.2 (Level A) pause
 * control for auto-moving content. Hover/focus pausing are conveniences;
 * the button is the law (keyboard and touch users have no hover).
 *
 * Marquee contract (CreaTech LAB-010, verified):
 *   - Two IDENTICAL sets on a max-content track; translate -50% loops
 *     invisibly — identical means gap-identical, or the seam twitches.
 *   - Duplicate set is aria-hidden: visual device, not content.
 *   - Pause via animation-play-state (never `animation: none`, which
 *     restarts the loop from the beginning).
 *   - aria-pressed on the toggle: announced as a toggle in a known
 *     state, not as two different buttons.
 *   - Reduced motion is a CUT, not a slowdown (CSS handles the static
 *     wrap; JS mirrors it in the button state).
 */
import { forwardRef, useEffect, useState, type HTMLAttributes, type ReactNode } from 'react';

export interface MaximalMarqueeProps extends HTMLAttributes<HTMLDivElement> {
  /** The items. Decorative words only — never put content a visitor
      needs in here (moving text can't be scanned, clicked, or read). */
  items: string[];
  /** Loop duration. Default 22s — slower reads calmer, never faster. */
  speed?: string;
  ariaLabel?: string;
}

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReduced(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

export const MaximalMarquee = forwardRef<HTMLDivElement, MaximalMarqueeProps>(
  function MaximalMarquee({ items, speed = '22s', ariaLabel, className = '', ...rest }, ref) {
    const reducedMotion = usePrefersReducedMotion();
    // Reduced motion forces the paused state — and the button says so.
    const [playing, setPlaying] = useState(!reducedMotion);
    useEffect(() => { setPlaying(!reducedMotion); }, [reducedMotion]);

    const set = (hidden: boolean) => (
      <ul className="max-marquee__set" aria-hidden={hidden || undefined}>
        {items.map((item) => (
          <li key={`${hidden ? 'copy' : 'orig'}-${item}`}>{item}</li>
        ))}
      </ul>
    );

    return (
      <div
        ref={ref}
        className={['max-marquee', !playing && 'is-paused', className].filter(Boolean).join(' ')}
        style={speed !== '22s' ? ({ '--max-marquee-speed': speed } as HTMLAttributes<HTMLDivElement>['style']) : undefined}
        {...rest}
      >
        <div className="max-marquee__viewport" aria-label={ariaLabel}>
          <div className="max-marquee__track">
            {set(false)}
            {/* The seam. Exact copy, hidden from AT so nothing is announced twice. */}
            {set(true)}
          </div>
        </div>
        {/* WCAG 2.2.2: the required mechanism. First control of the widget. */}
        <button
          type="button"
          className="max-btn"
          aria-pressed={!playing}
          onClick={() => setPlaying((p) => !p)}
        >
          {playing ? 'Pause ticker' : 'Play ticker'}
        </button>
      </div>
    );
  },
);

export interface MaximalPlateProps extends HTMLAttributes<HTMLDivElement> {
  /** Which measured plate the text sits on (see maximal.css plate table):
      paper (default) · pink (white text 5.19:1) · yellow (ink 10.38:1)
      · blue (INK text 4.96:1 — white on blue is banned). */
  variant?: 'paper' | 'pink' | 'yellow' | 'blue';
  /** Adds the press interaction (hover lean, active collapse). */
  press?: boolean;
  children: ReactNode;
}

const variantClass: Record<NonNullable<MaximalPlateProps['variant']>, string> = {
  paper: 'max-plate',
  pink: 'max-plate max-plate--pink',
  yellow: 'max-plate max-plate--yellow',
  blue: 'max-plate max-plate--blue',
};

export const MaximalPlate = forwardRef<HTMLDivElement, MaximalPlateProps>(
  function MaximalPlate({ variant = 'paper', press = false, className = '', children, ...rest }, ref) {
    return (
      <div
        ref={ref}
        className={[variantClass[variant], press && 'max-plate--press', className]
          .filter(Boolean)
          .join(' ')}
        {...rest}
      >
        {children}
      </div>
    );
  },
);

/**
 * Usage — decoration clashes, text sits on measured plates:
 *
 *   <section aria-label="Festival">
 *     <p className="max-sticker" style={{ '--max-rot': '-6deg' } as CSSProperties}>More is more</p>
 *     <h1 className="max-display">Turn it up</h1>
 *     <MaximalMarquee items={['Loud', 'Layered', 'Liminal']} ariaLabel="House words" />
 *     <MaximalPlate variant="blue" press>…blue plate, INK text…</MaximalPlate>
 *   </section>
 *
 * Rules (see SKILL.md): one curated clash palette (3 accents + 2 neutrals);
 * white-on-yellow and white-on-blue are banned pairs; every auto-motion
 * ships a pause button; maximalist MOMENT + calm zones, never wall-to-wall.
 */
