/**
 * skeu-switch.js — skeuomorphism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/skeuo.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): the switch is a real control —
 * role="switch" + aria-checked on a <button> (4.1.2), the LED is decoration
 * (aria-hidden), the CTA gradient's worst-case contrast is baked into the
 * tokens (#234f26-class fill), engraved legends = white shadow BELOW ink.
 *
 * Framework map: React → SkeuSwitch.tsx; plain HTML/Vue/Svelte/Angular →
 * <skeu-switch>; imperative → createSkeuSwitch / initSkeuo.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance a button as a skeuomorphic switch.
 * @param {HTMLButtonElement} el - gets .skeuo-switch; author supplies labels
 * @param {{checked?: boolean, disabled?: boolean, dark?: boolean, led?: boolean, onChange?: (v: boolean) => void}} [opts]
 */
export function createSkeuSwitch(el, opts = {}) {
  el.classList.add('skeuo-switch');
  if (opts.dark) el.classList.add('skeuo-switch--dark');
  el.setAttribute('role', 'switch');
  const set = (v) => {
    el.setAttribute('aria-checked', String(v));
    el.classList.toggle('is-on', v);
    const led = el.querySelector('.skeuo-led');
    if (led) {
      led.classList.toggle('skeuo-led--off', !v);
      led.setAttribute('aria-hidden', 'true'); // the LED is decoration only
    }
  };
  set(opts.checked ?? el.getAttribute('aria-checked') === 'true');
  if (opts.disabled) el.disabled = true;
  const onChange = (v) => {
    opts.onChange?.(v);
    el.dispatchEvent(new CustomEvent('skeu-change', { bubbles: true, detail: { checked: v } }));
  };
  const handler = () => onChange(el.getAttribute('aria-checked') !== 'true');
  el.addEventListener('click', handler);
  return {
    el,
    get checked() { return el.getAttribute('aria-checked') === 'true'; },
    set checked(v) { set(v); },
    destroy() { el.removeEventListener('click', handler); el.classList.remove('skeuo-switch', 'skeuo-switch--dark', 'is-on'); },
  };
}

/** Auto-init every `[data-skeu-switch]` element under `root`. */
export function initSkeuo(root = document) {
  return Array.from(root.querySelectorAll('[data-skeu-switch]')).map((el) =>
    createSkeuSwitch(el, {
      checked: el.hasAttribute('data-checked'),
      dark: el.hasAttribute('data-dark'),
      led: true,
    }),
  );
}

/* ---------------------------- Web Component ------------------------------ */

class SkeuSwitchElement extends HTMLElement {
  static get observedAttributes() {
    return ['checked', 'disabled', 'dark', 'label'];
  }
  connectedCallback() {
    if (!this.button) {
      this.button = document.createElement('button');
      this.button.type = 'button';
      // The visible knob/well markup lives in skeuo.css classes; the label
      // is the accessible name (attribute or slot text).
      this.button.innerHTML =
        '<span class="skeuo-switch__track"><span class="skeuo-switch__knob"></span></span>';
      const led = document.createElement('span');
      led.className = 'skeuo-led';
      led.setAttribute('aria-hidden', 'true');
      this.appendChild(this.button);
      this.appendChild(led);
      this._api = createSkeuSwitch(this.button, {
        dark: this.hasAttribute('dark'),
        checked: this.hasAttribute('checked'),
      });
      this.button.addEventListener('skeu-change', (e) => {
        this.toggleAttribute('checked', e.detail.checked);
        this.dispatchEvent(new CustomEvent(e.type, { bubbles: true, detail: e.detail }));
      });
    }
    this.sync();
  }
  attributeChangedCallback() {
    this.sync();
  }
  sync() {
    if (!this._api) return;
    this._api.checked = this.hasAttribute('checked');
    this.button.disabled = this.hasAttribute('disabled');
    const label = this.getAttribute('label') || this.textContent.trim();
    if (label) this.button.setAttribute('aria-label', label);
  }
  get checked() { return this.hasAttribute('checked'); }
  set checked(v) { this.toggleAttribute('checked', v); }
}

if (!customElements.get('skeu-switch')) {
  customElements.define('skeu-switch', SkeuSwitchElement);
}

if (typeof window !== 'undefined') {
  window.SkeuoUI = { createSkeuSwitch, initSkeuo, SkeuSwitchElement };
}

/**
 * Usage (plain HTML — requires skeuo.css):
 *
 *   <skeu-switch label="Power" checked></skeu-switch>
 *
 * Keyboard: Space toggles; the state is aria-checked, not just visual —
 * the glowing LED is aria-hidden garnish.
 */
