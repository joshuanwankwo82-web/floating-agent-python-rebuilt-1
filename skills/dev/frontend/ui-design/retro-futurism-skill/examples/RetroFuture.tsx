/**
 * RetroFuture.tsx — Skill #18: Retro-Futurism Design UI (React port)
 *
 * The glow law drives the component split: gradient-clipped chrome text
 * glows via filter drop-shadows, solid neon text glows via text-shadow,
 * and every BASE stop passes contrast with the glow off. The scene layers
 * (sun, grid, stars) are aria-hidden decoration; all content sits in the
 * stage-content plane above them.
 */
import {
  useEffect, useState,
  type HTMLAttributes, type ReactNode,
} from 'react';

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

export interface RetroStageProps extends HTMLAttributes<HTMLElement> {
  /** Accessible name for the pause control. */
  label: string;
  /** Render the slit-scan sun. Default: true */
  sun?: boolean;
  /** Render the 3D drifting grid floor. Default: true */
  grid?: boolean;
}

/**
 * The synthwave scene: sky gradient + optional sun + optional grid floor,
 * with a content plane above and the Pause-drift toggle (2.3.3).
 * One derived flag — drifting = !reduced && !userPaused — drives every
 * ambient layer via `.is-drifting` / `.is-paused`.
 */
export function RetroStage({
  label, sun = true, grid = true, children, ...rest
}: RetroStageProps) {
  const reduced = usePrefersReducedMotion();
  const [userPaused, setUserPaused] = useState(false);
  const drifting = !reduced && !userPaused;

  return (
    <section
      className={`rf ${drifting ? 'is-drifting' : 'is-paused'}`}
      {...rest}
    >
      {sun ? <div className="rf__sun" aria-hidden="true" /> : null}
      {grid ? <div className="rf__grid" aria-hidden="true" /> : null}
      <div className="rf__stage-content">{children}</div>
      <button
        type="button"
        className="rf__btn rf__btn--ghost"
        aria-pressed={!drifting}
        onClick={() => setUserPaused((p) => !p)}
      >
        {drifting ? `Pause ${label}` : `Resume ${label}`}
      </button>
    </section>
  );
}

/**
 * Chrome headline: the measured five-stop gradient (canon's dark band lifted
 * so EVERY stop passes 3:1 large-text), fallback ink before @supports, glow
 * via stacked drop-shadow filters — never text-shadow on clipped glyphs.
 */
export function ChromeHeadline({ children, ...rest }: HTMLAttributes<HTMLHeadingElement>) {
  return <h1 className="rf__chrome" {...rest}>{children}</h1>;
}

/** Solid neon text — text-shadow is correct here (glyphs are solid-filled). */
export function NeonText({ children, ...rest }: HTMLAttributes<HTMLSpanElement>) {
  return <span className="rf__neon" {...rest}>{children}</span>;
}

export interface PhosphorTerminalProps extends HTMLAttributes<HTMLDivElement> {
  lines: ReactNode[];
  /** Green (default) or amber phosphor — one hue per the phosphor law. */
  tone?: 'green' | 'amber';
  /** Mono label in the terminal bar. */
  title?: string;
}

/**
 * CRT terminal: bar + typed-feeling lines + block caret. The text is REAL
 * DOM text (the typing effect in the JS port is visual-only, with an
 * sr-only transcript). Scanlines ride the ::after overlay at the measured
 * 38% alpha; flicker and roll animate only while drifting.
 */
export function PhosphorTerminal({
  lines, tone = 'green', title, children, ...rest
}: PhosphorTerminalProps) {
  return (
    <div
      className={`rf-term ${tone === 'amber' ? 'rf-term--amber' : ''}`}
      role="group"
      aria-label={title ?? 'CRT terminal'}
      {...rest}
    >
      <p className="rf-term__bar">{title ?? '● tty0'}</p>
      <div className="rf-term__body">
        {lines.map((line, i) => <p key={i} style={{ margin: '0 0 4px' }}>{line}</p>)}
        <span className="rf-term__caret" aria-hidden="true" />
      </div>
      {children}
    </div>
  );
}

export interface NeonButtonProps extends HTMLAttributes<HTMLButtonElement> {
  variant?: 'cyan' | 'magenta' | 'ghost';
}

/** Neon-edged control: glow via box-shadow; focus is the yellow ring. */
export function NeonButton({
  variant = 'cyan', children, ...rest
}: NeonButtonProps) {
  const cls = variant === 'cyan' ? 'rf__btn' : `rf__btn rf__btn--${variant}`;
  return <button type="button" className={cls} {...rest}>{children}</button>;
}

/**
 * Usage:
 *   <RetroStage label="the drive">
 *     <p className="rf__neon">◆ SIDE A ◆</p>
 *     <ChromeHeadline>NIGHT DRIVE</ChromeHeadline>
 *     <NeonButton>Insert coin</NeonButton>
 *     <PhosphorTerminal title="tty0" lines={['$ boot --sequence retro', 'OK']} />
 *   </RetroStage>
 */
