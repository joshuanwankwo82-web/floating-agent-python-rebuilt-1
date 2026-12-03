/**
 * ProgressiveBlur.tsx — Skill #19: Progressive Blur UI (React port)
 *
 * The band is a tablecloth, not a plate: pointer-events none, aria-hidden,
 * and no content ever lives inside it. Text contrast is carried by the TINT
 * layer (measured per scheme), not by the blur. Modes: `auto` drops the
 * stack under prefers-reduced-transparency or missing backdrop-filter and
 * doubles the gradient tint instead.
 */
import {
  useEffect, useMemo, useState,
  type CSSProperties, type HTMLAttributes, type ReactNode,
} from 'react';

/** Canon radii: doubling downward reads as a perceptually linear ramp. */
const RADII = [48, 32, 16, 8, 4, 2, 1];

/** Live prefers-reduced-transparency (Safari 17+/Chromium; absent MQ = no match). */
export function usePrefersReducedTransparency(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-transparency: reduce)');
    const onChange = () => setReduced(mq.matches);
    onChange();
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);
  return reduced;
}

/** Live backdrop-filter capability (once false, stays false — engines don't unship). */
export function useBackdropFilterSupport(): boolean {
  const [supported] = useState(() =>
    typeof CSS !== 'undefined' &&
    (CSS.supports?.('backdrop-filter: blur(1px)') ||
      CSS.supports?.('-webkit-backdrop-filter: blur(1px)') || false),
  );
  return supported;
}

export type PBMode = 'auto' | 'blur' | 'gradient';

export interface ProgressiveEdgeProps {
  /** Which viewport edge the band hugs. */
  position: 'top' | 'bottom';
  /** auto = drop the stack when transparency is reduced or unsupported. */
  mode?: PBMode;
  /** Band height along the blur axis. Default: 96 */
  height?: number;
  /** Render the contrast tint above the layers. Default: true */
  tint?: boolean;
}

/**
 * One variable-blur edge. Layers are computed from the canon arrays — never
 * hand-authored per component. The scroll container is the positioning
 * context: an ancestor of the band must NOT create one with transform or
 * backdrop-filter if fixed-position bars are involved (containing-block trap).
 */
export function ProgressiveEdge({
  position, mode = 'auto', height = 96, tint = true,
}: ProgressiveEdgeProps) {
  const reducedTransparency = usePrefersReducedTransparency();
  const supported = useBackdropFilterSupport();
  const stackAllowed = mode === 'blur' || (mode === 'auto' && supported && !reducedTransparency);

  const layers = useMemo(
    () =>
      RADII.map((r, i) => {
        const step = 100 / RADII.length;                 // 12.5% per band
        const coreStart = i * step;
        const coreEnd = (i + 1) * step;
        const fadeStart = Math.max(0, coreStart - step);
        const fadeEnd = Math.min(100, coreEnd + step);
        const dir = position === 'top' ? 'to bottom' : 'to top';
        const mask = `linear-gradient(${dir}, transparent ${fadeStart}%, #000 ${coreStart}%, #000 ${coreEnd}%, transparent ${fadeEnd}%)`;
        return (
          <div
            key={r}
            className="pb-band__layer"
            style={{
              backdropFilter: `blur(${r}px)`,
              WebkitBackdropFilter: `blur(${r}px)`,
              WebkitMaskImage: mask,
              maskImage: mask,
            } as CSSProperties}
          />
        );
      }),
    [position],
  );

  return (
    <div
      className={`pb-band pb-band--${position}`}
      aria-hidden="true"
      style={{ height }}
    >
      {stackAllowed ? layers : null}
      {tint ? <div className="pb-band__tint" /> : null}
    </div>
  );
}

export interface PBShellProps extends HTMLAttributes<HTMLDivElement> {
  /** Sticky header content (sits on the TOP band's strong end). */
  header: ReactNode;
  /** Sticky footer content (sits on the BOTTOM band's strong end). */
  footer?: ReactNode;
  mode?: PBMode;
  children: ReactNode;
}

/**
 * Scroll shell: sticky bars + a progressive edge under each. The bars are
 * transparent — the band beneath carries their contrast (the tint law).
 */
export function PBShell({
  header, footer, mode = 'auto', children, ...rest
}: PBShellProps) {
  return (
    <div className={`pb-shell ${mode === 'gradient' ? 'pb is-gradient-only' : 'pb'}`} {...rest}>
      <header className="pb-bar pb-bar--top">{header}</header>
      <ProgressiveEdge position="top" mode={mode} />
      <div className="pb-feed">{children}</div>
      {footer ? (
        <>
          <ProgressiveEdge position="bottom" mode={mode} />
          <footer className="pb-bar pb-bar--bottom">{footer}</footer>
        </>
      ) : null}
    </div>
  );
}

/**
 * Usage:
 *   <PBShell mode="auto"
 *     header={<h1>Settings</h1>}
 *     footer={<PBButton>Save</PBButton>}>
 *     <PBCard tone="orange" title="…">…</PBCard>
 *   </PBShell>
 */
