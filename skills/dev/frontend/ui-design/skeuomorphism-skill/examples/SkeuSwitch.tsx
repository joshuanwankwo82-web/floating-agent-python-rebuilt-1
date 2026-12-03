/**
 * SkeuSwitch.tsx — mechanical toggle switch for React 18+.
 *
 * Pairs with examples/skeuo.css. The CSS renders the hardware (track,
 * metal thumb, grip lines); this component owns the physical semantics:
 * role="switch" + aria-checked + a visible text state label. A switch
 * that LOOKS mechanical must BEHAVE mechanically (slide + LED pairing) —
 * mismatched affordance is NN/g's failure mode #1 for skeuomorphism.
 *
 * Reuse as-is: stable API.
 */
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react';

export interface SkeuSwitchProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onChange'> {
  /** Mechanical state: true = ON (thumb right, LED lit). */
  on?: boolean;
  /** Accessible name, e.g. "Power". Rendered as an engraved label. */
  label: ReactNode;
}

export const SkeuSwitch = forwardRef<HTMLButtonElement, SkeuSwitchProps>(function SkeuSwitch(
  { on = false, label, className = '', ...rest },
  ref,
) {
  return (
    <span className={`skeuo-switch-wrap ${className}`}>
      <button
        ref={ref}
        type="button"
        role="switch"
        aria-checked={on}
        className="skeuo-switch"
        {...rest}
      >
        <span className="skeuo-switch__track" aria-hidden="true">
          <span className="skeuo-switch__thumb" data-on={on || undefined} />
        </span>
      </button>
      {/* State pairs: LED + text — never color alone (WCAG 1.4.1) */}
      <span className="skeuo-switch__state" data-on={on || undefined} aria-hidden="true">
        <span className="skeuo-led" data-on={on || undefined} />
        <span className="skeuo-switch__label">{on ? 'ON' : 'OFF'}</span>
      </span>
      <span className="visually-hidden">{typeof label === 'string' ? label : ''}</span>
      <span className="skeuo-switch__caption" aria-hidden="true">{label}</span>
    </span>
  );
});

/**
 * Usage:
 *
 *   <SkeuSwitch label="Power" on={power} onClick={() => setPower(!power)} />
 *
 * Notes:
 *  - Thumb travel is `translateX` on [data-on] in CSS — transform only,
 *    no layout reads. Reduced-motion kills the transition, not the travel.
 *  - The visible ON/OFF text + LED duplicate state; screen readers get
 *    role="switch" + aria-checked. Three redundant signals, zero ambiguity.
 *  - Never leave `label` empty: an unlabeled mechanical switch fails
 *    WCAG 4.1.2 (Name, Role, Value) no matter how realistic it looks.
 */
