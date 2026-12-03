/**
 * SoftRealism.tsx — Skill #20: 3D Soft Realism UI (React port)
 *
 * The material recipe is CSS (one gradient + one shadow stack per pigment);
 * components own semantics and the light model. Text is always ink on the
 * material's dark stop (measured); state never lives in the shadow alone.
 */
import {
  useEffect, useId, useState,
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

export type SRMaterial = 'clay' | 'sage' | 'butter' | 'peri' | 'porc' | 'teal';

export interface SoftButtonProps extends HTMLAttributes<HTMLButtonElement> {
  material?: SRMaterial;
  disabled?: boolean;
}

/** The squish law in three states (CSS owns the physics). */
export function SoftButton({
  material = 'sage', disabled, children, ...rest
}: SoftButtonProps) {
  return (
    <button
      type="button"
      className={`sr-m sr-btn sr--${material}`}
      aria-disabled={disabled || undefined}
      disabled={disabled}
      {...rest}
    >
      <span>{children}</span>
    </button>
  );
}

export interface SoftCardProps extends HTMLAttributes<HTMLDivElement> {
  material?: SRMaterial;
  hoverLift?: boolean;
  heading?: string;
  children?: ReactNode;
}

/** Material card; heading/p text ride the measured dark-stop ink. */
export function SoftCard({
  material = 'porc', hoverLift = false, heading, children, ...rest
}: SoftCardProps) {
  return (
    <div
      className={`sr-m sr-card ${hoverLift ? 'sr-card--hover' : ''} sr--${material}`}
      {...rest}
    >
      {heading ? <h3>{heading}</h3> : null}
      {children}
    </div>
  );
}

export interface SoftToggleProps {
  label: string;
  checked?: boolean;
  onChange?: (checked: boolean) => void;
}

/**
 * role="switch" (WCAG APG): aria-checked is the state, the track fill is
 * its visual, and the knob slide is its physics — three redundant channels.
 */
export function SoftToggle({ label, checked = false, onChange }: SoftToggleProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      className="sr-toggle"
      onClick={() => onChange?.(!checked)}
    >
      <span className="sr-toggle__track" aria-hidden="true">
        <span className="sr-toggle__knob" />
      </span>
      {label}
    </button>
  );
}

export interface SoftFieldProps extends HTMLAttributes<HTMLDivElement> {
  label: string;
  id?: string;
}

/** Recessed well: inverse light (north wall shadow, south wall catch). */
export function SoftField({ label, id, ...rest }: SoftFieldProps) {
  const autoId = useId();
  const fieldId = id ?? autoId;
  return (
    <div className="sr-field" {...rest}>
      <label htmlFor={fieldId}>{label}</label>
      <input id={fieldId} type="text" />
    </div>
  );
}

export interface SoftOrbProps {
  /** Material pigment for the sphere. Default: clay */
  material?: SRMaterial;
  /** Normalized activity 0–1 (breathes the silhouette). */
  activity?: number;
  /** Idle breathing when no activity is driving the orb. Default: true */
  idle?: boolean;
  /** Accessible name when the orb means something. */
  label?: string;
}

/**
 * CSS counterpart of the corpus voice-orb: activity is a CSS custom property
 * (--sr-activity), never React state per frame. Reduced motion freezes the
 * idle breathe; the orb is aria-hidden unless labeled (role="img").
 */
export function SoftOrb({
  material = 'clay', activity = 0, idle = true, label,
}: SoftOrbProps) {
  const reduced = usePrefersReducedMotion();
  const clamped = Math.max(0, Math.min(1, activity));
  return (
    <div
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className={`sr-orb sr--${material}`}
      style={{ '--sr-activity': reduced ? 0 : clamped } as React.CSSProperties}
    />
  );
}

/**
 * Usage (the .sr room + is-idle wrapper is the scene root):
 *   <div className="sr is-idle">
 *     <SoftButton material="sage">Press me</SoftButton>
 *     <SoftToggle label="Haptics" checked={on} onChange={setOn} />
 *     <SoftOrb material="clay" activity={level} label="Voice level" />
 *     <SoftCard material="porc" heading="Notes">…</SoftCard>
 *   </div>
 */
