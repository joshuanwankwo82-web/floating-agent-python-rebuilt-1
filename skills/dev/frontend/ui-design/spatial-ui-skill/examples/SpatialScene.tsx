/**
 * SpatialScene.tsx — depth-layered panels on a perspective stage (React 18+).
 *
 * Pairs with examples/spatial.css. CSS owns the camera chain
 * (viewport `perspective` -> scene `preserve-3d` -> layer depth -> panel);
 * this component owns the ONE interactive part: pointer parallax, and the
 * consent gate around it (WCAG 2.3.3 — interaction-triggered motion must
 * be disableable; `prefers-reduced-motion` is checked in JS AND CSS).
 *
 * The three laws (see SKILL.md):
 *   1. Depth is meaning — a `hero` layer per scene, backdrop carries no text.
 *   2. Motion is consent-based — parallax silently disables itself.
 *   3. Text lives on front planes — DOM order is the reading order; depth
 *      rearranges the eyes, never the tab sequence.
 */
import {
  forwardRef,
  useCallback,
  useEffect,
  useRef,
  type CSSProperties,
  type HTMLAttributes,
  type ReactNode,
} from 'react';

export type SpatialDepth = 'far' | 'mid' | 'near' | 'hero';

export interface SpatialSceneProps extends HTMLAttributes<HTMLDivElement> {
  /** Pointer parallax tilt. Default true; auto-disabled for reduced motion. */
  parallax?: boolean;
  children: ReactNode;
}

export interface SpatialLayerProps extends HTMLAttributes<HTMLDivElement> {
  depth: SpatialDepth;
  children: ReactNode;
}

const layerClass: Record<SpatialDepth, string> = {
  far: 'space__layer space__layer--far',
  mid: 'space__layer space__layer--mid',
  near: 'space__layer space__layer--near',
  hero: 'space__layer space__layer--hero',
};

function usePrefersReducedMotion(): boolean {
  const reduced = useRef(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    reduced.current = mq.matches;
    const onChange = (e: MediaQueryListEvent) => { reduced.current = e.matches; };
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced.current;
}

export const SpatialScene = forwardRef<HTMLDivElement, SpatialSceneProps>(
  function SpatialScene({ parallax = true, className = '', style, children, ...rest }, ref) {
    const sceneRef = useRef<HTMLDivElement>(null);
    const frame = useRef(0);
    const reducedMotion = usePrefersReducedMotion();
    const active = parallax && !reducedMotion;

    const onPointerMove = useCallback(
      (e: React.PointerEvent<HTMLDivElement>) => {
        if (!active || !sceneRef.current || e.pointerType !== 'mouse') return;
        const { clientX, clientY, currentTarget } = e;
        const rect = currentTarget.getBoundingClientRect();
        const nx = (clientX - rect.left) / rect.width * 2 - 1;  // -1..1
        const ny = (clientY - rect.top) / rect.height * 2 - 1;
        cancelAnimationFrame(frame.current);
        frame.current = requestAnimationFrame(() => {
          // Clamp to ±1 so the CSS --sp-tilt-max (3deg) is a hard comfort bound
          const tiltX = Math.max(-1, Math.min(1, nx));
          const tiltY = Math.max(-1, Math.min(1, ny));
          sceneRef.current!.style.setProperty('--tilt-x', `${tiltX * 3}deg`);
          sceneRef.current!.style.setProperty('--tilt-y', `${tiltY * -3}deg`);
        });
      },
      [active],
    );

    const onPointerLeave = useCallback(() => {
      if (!sceneRef.current) return;
      cancelAnimationFrame(frame.current);
      sceneRef.current!.style.setProperty('--tilt-x', '0deg');
      sceneRef.current!.style.setProperty('--tilt-y', '0deg');
    }, []);

    return (
      <div ref={ref} className="space" {...rest}>
        <div className="space__viewport">
          <div
            ref={(node) => {
              sceneRef.current = node;
              if (typeof ref === 'function') ref(node);
            }}
            className={['space__scene', className].filter(Boolean).join(' ')}
            style={style as CSSProperties}
            onPointerMove={onPointerMove}
            onPointerLeave={onPointerLeave}
          >
            {children}
          </div>
        </div>
      </div>
    );
  },
);

export const SpatialLayer = forwardRef<HTMLDivElement, SpatialLayerProps>(
  function SpatialLayer({ depth, className = '', children, ...rest }, ref) {
    return (
      <div ref={ref} className={[layerClass[depth], className].filter(Boolean).join(' ')} {...rest}>
        {children}
      </div>
    );
  },
);

/**
 * Usage — author in reading order; depth is a VISUAL attribute:
 *
 *   <SpatialScene aria-label="Product highlights">
 *     <SpatialLayer depth="hero">
 *       <article className="space__panel">…primary message…</article>
 *     </SpatialLayer>
 *     <SpatialLayer depth="mid">
 *       <article className="space__panel">…supporting panel…</article>
 *     </SpatialLayer>
 *     <SpatialLayer depth="far">…backdrop media, no body text…</SpatialLayer>
 *   </SpatialScene>
 *
 * Rules (see SKILL.md): one hero layer per scene; never put grouping
 * properties (overflow, opacity<1, filter, mask) on scene/layer elements —
 * they force `transform-style: flat` and silently collapse the depth.
 */
