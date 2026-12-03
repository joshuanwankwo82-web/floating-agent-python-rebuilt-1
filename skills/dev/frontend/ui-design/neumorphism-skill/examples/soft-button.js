/**
 * soft-button.js — neumorphism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/soft-ui.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): the pressed state is REAL (aria-pressed,
 * keyboard operable), the compliant palette (#767f8e boundary, #3553e0 CTA)
 * ships in the CSS tokens; soft shadows never substitute for focus rings.
 *
 * Framework map: React → SoftButton.tsx; plain HTML/Vue/Svelte/Angular →
 * <soft-button>; imperative → createSoftButton / initSoftUI.
 */

/* ------------------------------ vanilla engine --------------------------- */

const VARIANTS = ['raised', 'pressed', 'flat', 'concave', 'convex'];

/**
 * Enhance a button as a neumorphic soft button.
 * @param {HTMLButtonElement} el
 * @param {{variant?: string, toggle?: boolean, pressed?: boolean, accent?: string}} [opts]
 */
export function createSoftButton(el, opts = {}) {
  el.classList.add('soft-ui');
  const variant = VARIANTS.includes(opts.variant) ? opts.variant : 'raised';
  el.classList.add(`soft-ui--${variant}`);
  if (opts.accent) el.style.setProperty('--soft-accent', opts.accent);

  const toggle = opts.toggle ?? el.hasAttribute('data-toggle');
  if (toggle) {
    el.setAttribute('aria-pressed', String(opts.pressed ?? false));
    el.addEventListener('click', () => {
      const next = el.getAttribute('aria-pressed') !== 'true';
      el.setAttribute('aria-pressed', String(next));
      el.classList.toggle('soft-ui--pressed', next);
      el.classList.toggle('soft-ui--active', next);
      el.dispatchEvent(new CustomEvent('soft-toggle', { bubbles: true, detail: { pressed: next } }));
    });
  }
  return {
    el,
    set pressed(v) {
      el.setAttribute('aria-pressed', String(v));
      el.classList.toggle('soft-ui--pressed', v);
    },
    destroy() {
      el.classList.remove('soft-ui', ...VARIANTS.map((v) => `soft-ui--${v}`), 'soft-ui--active');
    },
  };
}

/** Auto-init every `[data-soft]` element under `root`. */
export function initSoftUI(root = document) {
  return Array.from(root.querySelectorAll('[data-soft]')).map((el) =>
    createSoftButton(el, {
      variant: el.dataset.soft || undefined,
      toggle: el.hasAttribute('data-toggle'),
      pressed: el.hasAttribute('data-pressed'),
      accent: el.dataset.accent,
    }),
  );
}

/* ---------------------------- Web Component ------------------------------ */

class SoftButtonElement extends HTMLElement {
  static get observedAttributes() {
    return ['variant', 'accent'];
  }
  connectedCallback() {
    if (!this.button) {
      // Wrap the slotted label in a real <button> so keyboard + AT work.
      this.button = document.createElement('button');
      this.button.type = 'button';
      while (this.firstChild) this.button.appendChild(this.firstChild);
      this.appendChild(this.button);
      this._api = createSoftButton(this.button, {
        variant: this.getAttribute('variant') || undefined,
        toggle: this.hasAttribute('toggle'),
        pressed: this.hasAttribute('pressed'),
        accent: this.getAttribute('accent') || undefined,
      });
      this.button.addEventListener('soft-toggle', (e) =>
        this.dispatchEvent(new CustomEvent(e.type, { bubbles: true, detail: e.detail })),
      );
    }
    this._api?.el.classList.forEach((c) => this.button.classList.add(c));
    if (this.hasAttribute('accent')) {
      this.button.style.setProperty('--soft-accent', this.getAttribute('accent'));
    }
  }
  attributeChangedCallback() {
    if (this._api) {
      const v = this.getAttribute('variant');
      if (v) {
        this.button.classList.remove(...VARIANTS.map((x) => `soft-ui--${x}`));
        this.button.classList.add(`soft-ui--${v}`);
      }
    }
  }
  get pressed() {
    return this.button?.getAttribute('aria-pressed') === 'true';
  }
  set pressed(v) {
    if (this._api) this._api.pressed = v;
  }
}

if (!customElements.get('soft-button')) {
  customElements.define('soft-button', SoftButtonElement);
}

if (typeof window !== 'undefined') {
  window.SoftUI = { createSoftButton, initSoftUI, SoftButtonElement };
}

/**
 * Usage (plain HTML — requires soft-ui.css):
 *
 *   <soft-button toggle>Do it</soft-button>
 *   <soft-button variant="concave" accent="#3553e0">CTA</soft-button>
 *
 * The toggle path flips aria-pressed + the pressed shadow inset — the same
 * contract SoftButton.tsx hands React state.
 */
