/**
 * AuroraUI.tsx — the aurora background treatment (React 18+, no dependencies).
 *
 * Pairs with examples/aurora.css (the style source of truth). The luminous
 * gradient field behind calm content: static radial blooms on the stage,
 * up to three blurred blob layers + one conic ribbon drifting on
 * transform-only keyframes inside a slow hue-rotate sky, grain overlay,
 * and a glass panel where text lives.
 *
 * THE LAW (see SKILL.md):
 *  - The dark base is mandatory (aurora over white dies) — the light theme
 *    is a DAWN variant: pastel blooms at 10-30% opacity.
 *  - Cap at 4 hues or the blends muddy to brown.
 *  - The worst-spot law: text lives on the glass panel (alpha 0.70 — the
 *    measured patch; the canon's 0.55 fails muted text over the teal bloom).
 *  - The performance contract: blur applied ONCE to static gradients; only
 *    transform animates (compositor-only); hue-rotate is the slowest layer.
 *  - Motion is stoppable: prefers-reduced-motion freezes everything (the
 *    static blooms are the flat design) and a visible Pause-drift toggle
 *    (aria-pressed) is the beyond-AAA user control.
 *  - Aurora is an accent backdrop — never behind tables, forms, or
 *    long-form reading (those live on panels or plain sections).
 */
import {
  useEffect,
  useRef,
  useState,
  type HTMLAttributes,
  type ReactNode,
} from 'react';

export interface AuroraBlob {
  hue: 'indigo' | 'teal' | 'pink';
  /** Position as CSS top/left/right/bottom values, e.g. { top: '-8%', left: '-10%' }. */
  at: { top?: string; left?: string; right?: string; bottom?: string };
}

const CANON_BLOBS: AuroraBlob[] = [
  { hue: 'indigo', at: { top: '-8%', left: '-10%' } },
  { hue: 'teal', at: { top: '6%', right: '-14%' } },
  { hue: 'pink', at: { bottom: '-18%', left: '18%' } },
];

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

export interface AuroraStageProps extends HTMLAttributes<HTMLElement> {
  children: ReactNode;
  /** Default: the 4-hue canon (indigo/teal/pink + violet in the CSS blooms).
   *  Override positions or drop hues via `blobs` — never exceed 4 hues. */
  blobs?: AuroraBlob[];
  /** Render the conic ribbon layer (blur 80px, saturate 1.4). Default true. */
  conic?: boolean;
  /** Render the grain overlay (SVG turbulence tile, 5% opacity). Default true. */
  grain?: boolean;
  /** Accessible label for the stage region. */
  label: string;
}

export function AuroraStage({
  children,
  blobs = CANON_BLOBS,
  conic = true,
  grain = true,
  label,
  ...rest
}: AuroraStageProps) {
  const reduced = usePrefersReducedMotion();
  const [userPaused, setUserPaused] = useState(false);
  const drifting = !reduced && !userPaused;

  return (
    <section
      className={`aur${drifting ? '' : ' is-paused'}`}
      aria-label={label}
      {...rest}
    >
      {/* The moving layers: decorative, pointer-transparent, frozen under reduce. */}
      <div className="aur__sky" aria-hidden="true">
        {conic && <div className="aur__conic" />}
        {blobs.map((b, i) => (
          <div
            key={i}
            className={`aur__blob aur__blob--${b.hue}`}
            style={{ top: b.at.top, left: b.at.left, right: b.at.right, bottom: b.at.bottom }}
          />
        ))}
      </div>
      {grain && <div className="aur__grain" aria-hidden="true" />}

      {/* The content plane: z-index 2, above all art. The pause toggle is
          the first control (2.3.3 beyond-AAA: motion is user-stoppable). */}
      <div className="aur__stage-content">
        <div className="aur__controls">
          <button
            type="button"
            className="aur__btn"
            aria-pressed={!drifting}
            onClick={() => setUserPaused((p) => !p)}
          >
            {drifting ? 'Pause drift' : 'Play drift'}
          </button>
          <span className="aur__hint" aria-live="polite">
            {reduced
              ? 'Drift frozen by your reduced-motion preference — the still sky is the design.'
              : drifting
                ? 'The sky drifts — pause it any time.'
                : 'Drift paused.'}
          </span>
        </div>
        {children}
      </div>
    </section>
  );
}

/** The glass surface where text lives (alpha 0.70 — the worst-spot patch). */
export function AuroraPanel({
  children,
  ...rest
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className="aur__panel" {...rest}>
      {children}
    </div>
  );
}

/**
 * Gradient headline: background-clip:text over a readable fallback color.
 * Every gradient stop passes 4.5:1 on the dark stage (SKILL.md table);
 * unsupported browsers simply show the solid ink.
 */
export function AuroraHeadline({
  children,
  ...rest
}: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h1 className="aur__headline" {...rest}>
      {children}
    </h1>
  );
}

/**
 * Usage:
 *
 *   <AuroraStage label="Aurora hero">
 *     <AuroraHeadline>Ship above the weather</AuroraHeadline>
 *     <AuroraPanel>
 *       <p>Body text lives here — measured against the worst spot.</p>
 *     </AuroraPanel>
 *   </AuroraStage>
 *
 * Rules (see SKILL.md): dark base mandatory; 4-hue cap; text on panels;
 * blur once, transform-only drift; reduce freezes; pause toggle ships;
 * never behind tables/forms/long-form reading.
 */
