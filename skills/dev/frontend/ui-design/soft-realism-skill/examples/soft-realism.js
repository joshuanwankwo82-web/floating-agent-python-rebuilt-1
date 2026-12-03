/**
 * soft-realism.js — Skill #20: 3D Soft Realism UI (universal port)
 *
 *   createSoftOrb(el, opts)  — activity engine: setActivity() drives the
 *     --sr-activity custom property (one style write per change, no rAF loop)
 *   initSoftRealism(root)    — auto-init [data-sr-orb] / [data-sr-toggle]
 *   <soft-orb> / <soft-toggle> — light-DOM Web Components
 *   window.SoftRealism       — everything above
 */

/* ---------------------------- orb engine ------------------------------------ */
/**
 * Builds the material sphere from the element's authored content (optional
 * label becomes the accessible name). setActivity clamps to 0–1 and writes
 * ONE custom property; the CSS does the squish (scale via calc). Reduced
 * motion pins activity to 0 live (the MQ is re-checked per call).
 */
export function createSoftOrb(el, opts = {}) {
  const material = opts.material ?? el.dataset.srMaterial ?? 'clay';
  const idle = opts.idle ?? el.dataset.srIdle !== 'false';
  const label = opts.label ?? el.getAttribute('aria-label') ?? undefined;
  const reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');

  el.classList.add('sr-orb', 'sr--' + material);
  if (label) {
    el.setAttribute('role', 'img');
    el.setAttribute('aria-label', label);
  } else {
    el.setAttribute('aria-hidden', 'true');
  }

  let current = 0;
  const apply = () => {
    const shown = reduceMQ.matches ? 0 : current;
    el.style.setProperty('--sr-activity', String(shown));
  };

  const scene = el.closest('.sr');
  if (idle && scene) scene.classList.add('is-idle');
  apply();

  return {
    el,
    setActivity(level) {
      current = Math.max(0, Math.min(1, Number(level) || 0));
      apply();
    },
    destroy() {
      el.classList.remove('sr-orb', 'sr--' + material);
      el.style.removeProperty('--sr-activity');
      if (!label) el.removeAttribute('aria-hidden');
      else { el.removeAttribute('role'); el.removeAttribute('aria-label'); }
    },
  };
}

/* ---------------------------- toggle element -------------------------------- */
/**
 * role="switch" with keyboard discipline: Space/Enter flip aria-checked;
 * the track fill + knob slide are the visuals (state never lives in the
 * shadow alone). Emits a `change` event for integrations.
 */
export function createSoftToggle(el) {
  if (el.dataset.srBound) return el._softToggle;
  el.dataset.srBound = 'true';
  el.setAttribute('role', 'switch');
  el.setAttribute('aria-checked', el.getAttribute('aria-checked') ?? 'false');
  if (!el.classList.contains('sr-toggle')) el.classList.add('sr-toggle');

  const track = document.createElement('span');
  track.className = 'sr-toggle__track';
  track.setAttribute('aria-hidden', 'true');
  const knob = document.createElement('span');
  knob.className = 'sr-toggle__knob';
  track.appendChild(knob);
  el.prepend(track);

  const flip = () => {
    const next = el.getAttribute('aria-checked') !== 'true';
    el.setAttribute('aria-checked', String(next));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  };
  el.addEventListener('click', flip);
  el.addEventListener('keydown', (e) => {
    if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); flip(); }
  });

  el._softToggle = {
    el,
    destroy() {
      el.removeEventListener('click', flip);
      delete el.dataset.srBound;
    },
  };
  return el._softToggle;
}

/* ---------------------------- auto-init ------------------------------------- */
export function initSoftRealism(root = document) {
  const orbs = [];
  for (const el of root.querySelectorAll('[data-sr-orb]')) {
    orbs.push(createSoftOrb(el, {
      material: el.dataset.srMaterial,
      idle: el.dataset.srIdle !== 'false',
      label: el.getAttribute('aria-label') || undefined,
    }));
  }
  for (const el of root.querySelectorAll('[data-sr-toggle]')) {
    createSoftToggle(el);
  }
  return orbs;
}

/* ---------------------------- Web Components -------------------------------- */
class SoftOrbElement extends HTMLElement {
  connectedCallback() {
    this._orb = createSoftOrb(this, {
      material: this.dataset.srMaterial,
      idle: this.dataset.srIdle !== 'false',
      label: this.getAttribute('aria-label') || undefined,
    });
  }
}
class SoftToggleElement extends HTMLElement {
  connectedCallback() {
    createSoftToggle(this);
  }
}
if (!customElements.get('soft-orb')) customElements.define('soft-orb', SoftOrbElement);
if (!customElements.get('soft-toggle')) customElements.define('soft-toggle', SoftToggleElement);

/* ---------------------------- exports --------------------------------------- */
const SoftRealism = { createSoftOrb, createSoftToggle, initSoftRealism };
export default SoftRealism;
if (typeof window !== 'undefined') window.SoftRealism = SoftRealism;
