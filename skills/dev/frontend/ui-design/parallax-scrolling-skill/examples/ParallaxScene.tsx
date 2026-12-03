/**
 * ParallaxScene.tsx — parallax scrolling (React 18+, no dependencies).
 *
 * The JS-parity engine for parallax-scrolling-skill: where the CSS
 * scroll-driven timeline (`animation-timeline: view()`) is unavailable,
 * this component reproduces starc007's parallax.tsx exactly — progress
 * p ∈ [0,1] as the element crosses the viewport, symmetric ±travel drift
 * around the element's natural position, and the loose follow spring
 * (stiffness 120, damping 30, mass 0.6) integrated by hand.
 *
 * THE MATH (parallax.tsx, ported):
 *   p = (viewportH - rect.top) / (viewportH + rect.height)  // start-end -> end-start
 *   target = speed * 100 * (1 - 2p)   // +travel at p=0, -travel at p=1
 *   speed 0.1-0.5 reads best; positive = foreground (faster),
 *   negative = background (slower) — the rate canon lives in SKILL.md.
 *
 * THE LAW: reduced motion = NO transform at all (the repo's exact behavior:
 * `style = {}`); layers are decorative (aria-hidden at the markup layer);
 * content rides the stable plane; one rAF per layer gated by
 * IntersectionObserver so off-screen layers cost nothing; transform writes
 * only — never top/margin/background-position.
 *
 * Prefer examples/parallax.css (the view() timeline) as the primary engine;
 * mount this where support is missing — CSS.supports('(animation-timeline:
 * view())') decides. Both engines share the same drift/sign contract.
 */
import {
  useEffect,
  useRef,
  useState,
  type HTMLAttributes,
  type ReactNode,
} from 'react';

/** The loose follow spring: trails the scroll smoothly; looser than UI
 *  springs on purpose (parallax.tsx's exact constants). */
const SPRING = { stiffness: 120, damping: 30, mass: 0.6 };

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

export interface ParallaxLayerProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  /** Drift as a fraction of viewport crossing. Positive = foreground
   *  (faster), negative = background (slower). 0.1–0.5 reads best. */
  speed?: number;
  /** Drift axis. Default "y". */
  axis?: 'x' | 'y';
  /** Spring-smooth the drift (stiffness 120, damping 30, mass 0.6).
   *  Disabled automatically under reduced motion. */
  spring?: boolean;
}

/**
 * One parallax layer. Scene art must be aria-hidden at the call site:
 * `<ParallaxLayer aria-hidden="true" …>`. Content NEVER rides a layer.
 */
export function ParallaxLayer({
  children,
  speed = 0.3,
  axis = 'y',
  spring = true,
  ...rest
}: ParallaxLayerProps) {
  const ref = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();
  const s = useRef({ drift: 0, vel: 0, visible: false, raf: 0 });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    // Off-screen layers cost nothing (the IntersectionObserver gate).
    const io = new IntersectionObserver(
      ([entry]) => { s.current.visible = entry.isIntersecting; },
      { rootMargin: '20% 0px' },
    );
    io.observe(el);

    let last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      if (s.current.visible && !reduced) {
        const rect = el.getBoundingClientRect();
        const p = (window.innerHeight - rect.top) / (window.innerHeight + rect.height);
        const target = speed * 100 * (1 - 2 * p);          // symmetric ±travel
        if (spring) {
          const a = (SPRING.stiffness * (target - s.current.drift) - SPRING.damping * s.current.vel) / SPRING.mass;
          s.current.vel += a * dt;
          s.current.drift += s.current.vel * dt;
        } else {
          s.current.drift = target;
        }
        const prop = axis === 'x' ? 'translateX' : 'translateY';
        el.style.transform = `${prop}(${s.current.drift.toFixed(2)}px)`;
      } else if (reduced && el.style.transform) {
        el.style.transform = '';                            // static: no drift
        s.current.drift = 0; s.current.vel = 0;
      }
      s.current.raf = requestAnimationFrame(tick);
    };
    s.current.raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(s.current.raf); io.disconnect(); };
  }, [speed, axis, spring, reduced]);

  return (
    <div ref={ref} {...rest} style={{ willChange: reduced ? undefined : 'transform', ...rest.style }}>
      {children}
    </div>
  );
}

export interface ParallaxProgressBarProps {
  /** Fixed reading-progress bar. CSS scroll(root) drives it where supported
   *  (parallax.css); this rAF fallback writes scaleX otherwise. */
  className?: string;
}

export function ParallaxProgressBar({ className }: ParallaxProgressBarProps) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (typeof CSS !== 'undefined' && CSS.supports?.('animation-timeline: scroll()')) return;
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    const tick = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      el.style.transform = `scaleX(${max > 0 ? window.scrollY / max : 0})`;
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);
  return <div ref={ref} className={className} aria-hidden="true" style={{ transformOrigin: '0 50%' }} />;
}

/**
 * Usage:
 *
 *   <section className="plx">
 *     <div className="plx__scene">
 *       <ParallaxLayer className="plx__layer plx__layer--sun" speed={-0.15} aria-hidden />
 *       <ParallaxLayer className="plx__layer plx__layer--ridge-far" speed={-0.25} aria-hidden />
 *       <ParallaxLayer className="plx__layer plx__layer--ridge-near" speed={-0.45} aria-hidden />
 *       <h1>The stable plane</h1>            // content: NEVER a layer
 *       <p>Everything readable stays here.</p>
 *     </div>
 *   </section>
 *   <ParallaxProgressBar className="plx__progress" />
 *
 * Rules (see SKILL.md): scene art is aria-hidden decoration; content rides
 * the stable plane; ≤ 3 differential layers; reduced motion = static scene;
 * the CSS view() timeline is the primary engine — this is parity + fallback.
 */
