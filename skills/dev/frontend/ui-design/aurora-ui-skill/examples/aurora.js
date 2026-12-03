/**
 * aurora.js — aurora UI, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/aurora.css (style source of truth — light-DOM WC).
 * The stage builder, ported from the demo and AuroraUI.tsx: dark base +
 * static blooms are pure CSS (no JS needed); this engine adds the moving
 * layers (sky wrapper + blobs + conic ribbon), the grain overlay, and the
 * Pause-drift toggle (2.3.3 beyond-AAA) with live reduced-motion tracking.
 *
 * Framework map: React → AuroraUI.tsx; plain HTML/Vue/Svelte/Angular →
 * <aurora-stage> + <aurora-panel>; imperative → createAuroraStage / initAurora.
 */

/* ------------------------------ vanilla engine --------------------------- */

const HUE_CLASS = { indigo: 1, teal: 1, pink: 1 };

/**
 * Turn an element into an aurora stage: builds the sky (blobs + conic),
 * grain, pause control, and content plane. Existing children move into
 * the content plane untouched (light DOM — real, focusable, semantic).
 * @param {HTMLElement} el
 * @param {{blobs?: Array<'indigo'|'teal'|'pink'>, conic?: boolean, grain?: boolean, label?: string}} [opts]
 */
export function createAuroraStage(el, opts = {}) {
  el.classList.add('aur');
  if (opts.label) el.setAttribute('aria-label', opts.label);

  const sky = document.createElement('div');
  sky.className = 'aur__sky';
  sky.setAttribute('aria-hidden', 'true');
  if (opts.conic !== false) {
    const conic = document.createElement('div');
    conic.className = 'aur__conic';
    sky.appendChild(conic);
  }
  (opts.blobs || ['indigo', 'teal', 'pink']).forEach((hue) => {
    if (!HUE_CLASS[hue]) return;
    const blob = document.createElement('div');
    blob.className = `aur__blob aur__blob--${hue}`;
    sky.appendChild(blob);
  });

  if (opts.grain !== false) {
    const grain = document.createElement('div');
    grain.className = 'aur__grain';
    grain.setAttribute('aria-hidden', 'true');
    el.appendChild(grain);
  }

  // Capture the author's children FIRST, then move them into the content
  // plane after the controls — art stays outside, content stays semantic.
  const content = document.createElement('div');
  content.className = 'aur__stage-content';
  const controls = document.createElement('div');
  controls.className = 'aur__controls';
  const toggle = document.createElement('button');
  toggle.type = 'button';
  toggle.className = 'aur__btn';
  toggle.setAttribute('aria-pressed', 'false');
  toggle.textContent = 'Pause drift';
  const hint = document.createElement('span');
  hint.className = 'aur__hint';
  hint.setAttribute('aria-live', 'polite');
  hint.textContent = 'The sky drifts — pause it any time.';
  controls.append(toggle, hint);
  content.appendChild(controls);
  const authorChildren = Array.from(el.childNodes).filter((n) => n !== sky);
  el.prepend(sky);
  authorChildren.forEach((n) => content.appendChild(n));
  el.appendChild(content);

  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const sync = () => {
    const drifting = !reduce.matches && toggle.getAttribute('aria-pressed') === 'false';
    el.classList.toggle('is-paused', !drifting);
    toggle.textContent = drifting ? 'Pause drift' : 'Play drift';
    hint.textContent = reduce.matches
      ? 'Drift frozen by your reduced-motion preference — the still sky is the design.'
      : drifting
        ? 'The sky drifts — pause it any time.'
        : 'Drift paused.';
  };
  const onToggle = () => {
    toggle.setAttribute('aria-pressed', String(toggle.getAttribute('aria-pressed') !== 'true'));
    sync();
  };
  toggle.addEventListener('click', onToggle);
  reduce.addEventListener('change', sync);
  sync();

  return {
    el,
    set paused(v) { toggle.setAttribute('aria-pressed', String(v)); sync(); },
    destroy() {
      toggle.removeEventListener('click', onToggle);
      reduce.removeEventListener('change', sync);
      sky.remove();
      el.querySelector('.aur__grain')?.remove();
      while (content.firstChild) el.insertBefore(content.firstChild, content);
      content.remove();
      el.classList.remove('aur', 'is-paused');
    },
  };
}

/** Auto-init every `[data-aurora]` element under `root`. */
export function initAurora(root = document) {
  return Array.from(root.querySelectorAll('[data-aurora]')).map((el) =>
    createAuroraStage(el, {
      blobs: el.dataset.blobs ? el.dataset.blobs.split(',') : undefined,
      conic: el.dataset.conic !== 'false',
      grain: el.dataset.grain !== 'false',
      label: el.dataset.label,
    }));
}

/* ---------------------------- Web Components ----------------------------- */

class AuroraStageElement extends HTMLElement {
  static get observedAttributes() { return ['label', 'blobs', 'conic', 'grain']; }
  connectedCallback() {
    if (!this._api) {
      this._api = createAuroraStage(this, {
        blobs: this.getAttribute('blobs') ? this.getAttribute('blobs').split(',') : undefined,
        conic: this.getAttribute('conic') !== 'false',
        grain: this.getAttribute('grain') !== 'false',
        label: this.getAttribute('label') || undefined,
      });
    }
  }
  disconnectedCallback() { this._api?.destroy(); this._api = null; }
  get paused() { return this.hasAttribute('paused'); }
  set paused(v) { this._api && (this._api.paused = v); }
}
class AuroraPanelElement extends HTMLElement {
  connectedCallback() { this.classList.add('aur__panel'); }
}
if (!customElements.get('aurora-stage')) customElements.define('aurora-stage', AuroraStageElement);
if (!customElements.get('aurora-panel')) customElements.define('aurora-panel', AuroraPanelElement);

if (typeof window !== 'undefined') {
  window.AuroraUI = { createAuroraStage, initAurora, AuroraStageElement, AuroraPanelElement };
}

/**
 * Usage (plain HTML — requires aurora.css):
 *
 *   <aurora-stage label="Aurora hero">
 *     <aurora-panel>
 *       <h1 class="aur__headline">Ship above the weather</h1>
 *       <p>Body text lives on the panel — measured worst-spot.</p>
 *     </aurora-panel>
 *   </aurora-stage>
 *
 * The stage's dark base + static blooms are pure CSS (works with no JS);
 * this engine only adds motion + the pause control.
 */
