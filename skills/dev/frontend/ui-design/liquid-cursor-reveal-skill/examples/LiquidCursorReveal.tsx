/**
 * LiquidCursorReveal.tsx — the liquid cursor reveal (React 18+, no deps).
 *
 * A feathered elliptical mask trails the pointer with lag (the mask's
 * "mass") and stretches along cursor velocity, revealing an aligned
 * liquid twin of the content beneath. Pairs with
 * examples/liquid-cursor-reveal.css.
 *
 * THE LAW (see SKILL.md):
 *  - The reveal layer is aria-hidden decoration; the BASE layer carries
 *    the semantics and is complete without the effect.
 *  - Pointer-only discovery is banned: a visible sweep control runs the
 *    mask for keyboard users; touch gets tap-to-sweep.
 *  - The mask collapses on pointer exit AND window blur (1.4.13 — never
 *    leave a stale spotlight).
 *  - The follower is gated: enabled = hover-capable && !reduced-motion
 *    (the magnetic.tsx guard — touch fires phantom hovers); reduced
 *    motion gets no lag, no stretch, no trail.
 *  - rAF lerp follower: target = raw pointer, follower += (target −
 *    follower) × lag; velocity stretches the ellipse axes (rx grows,
 *    ry shrinks) — axis-aligned; an SVG mask is the upgrade path for
 *    rotation-true stretch.
 */
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from 'react';

export interface LiquidCursorRevealProps {
  /** The real content — carries semantics, always visible. */
  base: ReactNode;
  /** The liquid twin — decorative duplication, shown only through the mask. */
  reveal: ReactNode;
  /** Resting mask radius in px. */
  radius?: number;
  /** Lerp factor: the mask's "mass". Lower = heavier. Default 0.16. */
  lag?: number;
  /** Velocity stretch gain: how much fast movement elongates the ellipse. */
  stretch?: number;
  /** Accessible label for the sweep control. */
  sweepLabel?: string;
}

const FEATHER =
  'radial-gradient(ellipse var(--lcr-rx) var(--lcr-ry) at var(--lcr-x) var(--lcr-y),' +
  ' #000 0%, #000 var(--lcr-feather), rgb(0 0 0 / 0.75) 60%,' +
  ' rgb(0 0 0 / 0.4) 75%, rgb(0 0 0 / 0.12) 88%, transparent 100%)';

/** Motion-media-query hook: live-tracked, defaults false. */
function useMedia(query: string): boolean {
  const [matches, setMatches] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(query);
    setMatches(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setMatches(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [query]);
  return matches;
}

export function LiquidCursorReveal({
  base,
  reveal,
  radius = 160,
  lag = 0.16,
  stretch = 0.5,
  sweepLabel = 'Sweep the liquid reveal',
}: LiquidCursorRevealProps) {
  const frameRef = useRef<HTMLDivElement>(null);
  const revealRef = useRef<HTMLParagraphElement>(null);
  const raf = useRef(0);
  // Follower state lives in refs — the 60fps loop never re-renders React.
  const st = useRef({
    tx: 0, ty: 0,       // pointer target
    fx: 0, fy: 0,       // lerped follower
    px: 0, py: 0,       // previous follower (velocity source)
    r: 0, tr: 0,        // current / target radius (expand + collapse)
    s: 0,               // velocity stretch 0..0.6
    sweeping: false,    // keyboard/touch sweep animation
    sweepT: 0,
  });
  const reduced = useMedia('(prefers-reduced-motion: reduce)');
  const canHover = useMedia('(hover: hover) and (pointer: fine)');
  const enabled = canHover && !reduced;      // the magnetic.tsx guard
  const [sweeping, setSweeping] = useState(false);

  const paint = useCallback(() => {
    const el = revealRef.current;
    const f = st.current;
    if (!el) return;
    el.style.setProperty('--lcr-x', `${f.fx}px`);
    el.style.setProperty('--lcr-y', `${f.fy}px`);
    const rx = f.r * (1 + f.s);
    const ry = Math.max(8, f.r * (1 - f.s * 0.6));
    el.style.setProperty('--lcr-rx', `${rx}px`);
    el.style.setProperty('--lcr-ry', `${ry}px`);
  }, []);

  // THE loop: lag toward the pointer, stretch along velocity, decay.
  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) return;
    const f = st.current;
    const tick = (now: number) => {
      if (f.sweeping) {
        // Keyboard/touch sweep: the mask glides across the frame once.
        const p = Math.min(1, (now - f.sweepT) / (reduced ? 1 : 1200));
        const eased = 1 - (1 - p) ** 3;
        f.fx = -f.r * 2 + (frame.clientWidth + f.r * 4) * eased;
        f.fy = frame.clientHeight / 2;
        f.tr = radius;
        if (p >= 1) { f.sweeping = false; f.tr = 0; setSweeping(false); }
      } else {
        f.fx += (f.tx - f.fx) * (reduced ? 1 : lag);   // reduced: no lag
        f.fy += (f.ty - f.fy) * (reduced ? 1 : lag);
        f.tr = enabled ? radius : 0;
      }
      f.r += (f.tr - f.r) * 0.14;                      // expand + collapse
      if (reduced) { f.s = 0; }                        // no stretch under reduce
      else {
        const v = Math.hypot(f.fx - f.px, f.fy - f.py); // px since last frame
        f.s = Math.min(0.6, Math.max(f.s * 0.9, (v / 40) * stretch));
      }
      f.px = f.fx; f.py = f.fy;
      paint();
      raf.current = requestAnimationFrame(tick);
    };
    raf.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf.current);
  }, [enabled, lag, reduced, radius, stretch, paint]);

  // Pointer exit + window blur collapse the mask (1.4.13: never stale).
  useEffect(() => {
    const onBlur = () => { st.current.tr = 0; };
    window.addEventListener('blur', onBlur);
    return () => window.removeEventListener('blur', onBlur);
  }, []);

  const onPointerMove = (e: ReactPointerEvent) => {
    const f = st.current;
    const rect = frameRef.current?.getBoundingClientRect();
    if (!rect) return;
    f.tx = e.clientX - rect.left;       // local coordinate space (MengTo canon)
    f.ty = e.clientY - rect.top;
  };
  const onPointerEnter = () => { if (enabled) st.current.tr = radius; };
  const onPointerLeave = () => { st.current.tr = 0; };
  const onTap = () => {                 // touch: tap-to-sweep (2.1.1 fallback)
    const f = st.current;
    f.sweepT = performance.now();
    f.sweeping = true;
    setSweeping(true);
  };

  const sweep = () => {
    const f = st.current;
    if (reduced) {
      // Reduced motion: an instant toggle, no animation.
      f.r = f.r > radius / 2 ? 0 : radius;
      f.fx = f.fx || 120; f.fy = f.fy || 120;
      paint();
      return;
    }
    f.sweepT = performance.now();
    f.sweeping = true;
    setSweeping(true);
  };

  return (
    <div className="lcr">
      <div
        className="lcr__frame"
        ref={frameRef}
        onPointerMove={onPointerMove}
        onPointerEnter={onPointerEnter}
        onPointerLeave={onPointerLeave}
        onPointerDown={canHover ? undefined : onTap}   // touch: tap-to-sweep
      >
        {/* The BASE layer is the content — complete without the effect. */}
        <p className="lcr__layer lcr__layer--base">{base}</p>
        {/* The reveal twin: aria-hidden decoration, click-through, masked. */}
        <p
          className="lcr__layer lcr__layer--reveal"
          ref={revealRef}
          aria-hidden="true"
          style={{
            WebkitMaskImage: FEATHER,
            maskImage: FEATHER,
            ['--lcr-feather' as string]: '40%',
          }}
        >
          {reveal}
        </p>
      </div>

      <div className="lcr__controls">
        {/* SC 2.1.1: the sweep — pointer-independent access to the reveal */}
        <button type="button" className="lcr__btn" onClick={sweep}>
          {sweeping ? 'Sweeping…' : sweepLabel}
        </button>
      </div>
      <p className="lcr__hint">
        Move the cursor across the headline to reveal the liquid treatment —
        keyboard users can sweep it with the button; the text below always carries the message.
      </p>
    </div>
  );
}

/**
 * Usage:
 *
 *   <LiquidCursorReveal
 *     base={<>"Design that flows <em>beneath</em> the surface."</>}
 *     reveal={<>Design that flows <strong>beneath</strong> the surface.</>}
 *   />
 *
 * Rules (see SKILL.md): reveal is aria-hidden duplication; base is the
 * content; sweep button for keyboard; tap-to-sweep on touch; mask
 * collapses on exit/blur; reduced motion = no lag/stretch/trail.
 */
