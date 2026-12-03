/**
 * flat-ui.js — flat design, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/flat.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): action #2471a3 (5.30:1 text / 4.61:1
 * boundary), hover ladder 6.66/8.36, white-on-Peter-River banned, alerts =
 * glyph + word + fill (never color alone), ghost buttons ship strengthened
 * (2px ≥3:1) or not at all, yellow focus ring trap avoided.
 *
 * Framework map: React → FlatUI.tsx; plain HTML/Vue/Svelte/Angular →
 * <flat-button>, <flat-field>, <flat-alert>; imperative → initFlat.
 */

/* ------------------------------ vanilla engine --------------------------- */

const BUTTON_VARIANTS = ['primary', 'secondary', 'danger'];
const TONES = {
  info: { glyph: 'ℹ', word: 'Info' },
  success: { glyph: '✓', word: 'Success' },
  warning: { glyph: '⚠', word: 'Warning' },
  danger: { glyph: '✕', word: 'Error' },
};

/**
 * Enhance a button as a flat button.
 * @param {HTMLButtonElement} button
 * @param {{variant?: string, ghost?: boolean}} [opts]
 */
export function createFlatButton(button, opts = {}) {
  button.classList.add('btn');
  const variant = BUTTON_VARIANTS.includes(opts.variant) ? opts.variant : 'primary';
  button.classList.add(`btn--${variant}`);
  // The ghost-button law: a borderless/weak-outline button only ships
  // strengthened — 2px border at ≥3:1 — never the weak form.
  if (opts.ghost) button.style.borderWidth = '2px';
  return {
    el: button,
    destroy() { button.classList.remove('btn', ...BUTTON_VARIANTS.map((v) => `btn--${v}`)); },
  };
}

/**
 * Enhance an input as a flat field (visible label required — flat carried
 * the minimalism lesson forward).
 * @param {HTMLInputElement} input
 */
export function createFlatField(input) {
  const field = input.closest('.field') || input.parentElement;
  field.classList.add('field');
  const label = field.querySelector('label');
  if (!label) {
    console.warn('[flat] FlatField refused: visible <label> required (SC 3.3.2).');
  } else {
    if (!input.id) input.id = `flat-field-${Math.random().toString(36).slice(2, 8)}`;
    label.setAttribute('for', input.id);
  }
  return { el: input, destroy() {} };
}

/**
 * Build a flat alert: glyph + word + fill, optionally live.
 * @param {HTMLElement} host - element to mount into
 * @param {{tone: 'info'|'success'|'warning'|'danger', title: string, body?: string, live?: boolean}} opts
 */
export function createFlatAlert(host, opts) {
  const tone = TONES[opts.tone] ? opts.tone : 'info';
  const { glyph, word } = TONES[tone];
  const alert = document.createElement('div');
  alert.className = `alert alert--${tone}`;
  alert.setAttribute('role', tone === 'danger' || tone === 'warning' ? 'alert' : 'status');
  // glyph + word + fill — never color alone (SC 1.4.1); markup matches the
  // demo contract: .alert > span[aria-hidden] + span > strong + message.
  alert.innerHTML =
    `<span aria-hidden="true">${glyph}</span>` +
    `<span><strong>${word}</strong></span>`;
  const title = document.createElement('span');
  title.textContent = opts.title;
  alert.lastElementChild.appendChild(title);
  if (opts.body) {
    const body = document.createElement('span');
    body.textContent = ` ${opts.body}`;
    alert.appendChild(body);
  }
  host.appendChild(alert);
  return {
    el: alert,
    destroy() { alert.remove(); },
  };
}

/** Auto-init: `[data-flat-btn]`, `[data-flat-field]`, `[data-flat-alert]`. */
export function initFlat(root = document) {
  root.querySelectorAll('[data-flat-btn]').forEach((el) =>
    createFlatButton(el, { variant: el.dataset.flatBtn || undefined, ghost: el.hasAttribute('data-ghost') }));
  root.querySelectorAll('[data-flat-field]').forEach((el) => createFlatField(el));
  root.querySelectorAll('[data-flat-alert]').forEach((el) =>
    createFlatAlert(el, {
      tone: el.dataset.flatAlert,
      title: el.dataset.title || '',
      body: el.dataset.body,
      live: true,
    }));
}

/* ---------------------------- Web Components ----------------------------- */

class FlatButtonElement extends HTMLElement {
  static get observedAttributes() { return ['variant', 'ghost']; }
  connectedCallback() {
    if (!this.button) {
      this.button = document.createElement('button');
      this.button.type = 'button';
      while (this.firstChild) this.button.appendChild(this.firstChild);
      this.appendChild(this.button);
    }
    createFlatButton(this.button, { variant: this.getAttribute('variant') || undefined, ghost: this.hasAttribute('ghost') });
  }
  attributeChangedCallback() { if (this.button) this.connectedCallback(); }
}
class FlatFieldElement extends HTMLElement {
  connectedCallback() {
    const input = this.querySelector('input');
    const label = this.querySelector('label');
    if (input && label) {
      this.classList.add('field');
      if (!input.id) input.id = `flat-field-${Math.random().toString(36).slice(2, 8)}`;
      label.setAttribute('for', input.id);
      input.classList.add('field__input');
    } else {
      console.warn('[flat] <flat-field> needs a <label> and an <input> (label-required).');
    }
  }
}
class FlatAlertElement extends HTMLElement {
  static get observedAttributes() { return ['tone', 'title', 'body']; }
  connectedCallback() { this.apply(); }
  attributeChangedCallback() { this.apply(); }
  apply() {
    if (this.alert) this.alert.remove();
    this._mount = document.createElement('div');
    this.appendChild(this._mount);
    createFlatAlert(this._mount, {
      tone: this.getAttribute('tone') || 'info',
      title: this.getAttribute('title') || '',
      body: this.getAttribute('body') || undefined,
    });
  }
}
if (!customElements.get('flat-button')) customElements.define('flat-button', FlatButtonElement);
if (!customElements.get('flat-field')) customElements.define('flat-field', FlatFieldElement);
if (!customElements.get('flat-alert')) customElements.define('flat-alert', FlatAlertElement);

if (typeof window !== 'undefined') {
  window.FlatUI = { createFlatButton, createFlatField, createFlatAlert, initFlat, FlatButtonElement, FlatFieldElement, FlatAlertElement };
}

/**
 * Usage (plain HTML — requires flat.css):
 *
 *   <flat-button variant="primary">Save</flat-button>
 *   <flat-field><label for="n">Name</label><input id="n" /></flat-field>
 *   <flat-alert tone="danger" title="Save failed" body="Check the network."></flat-alert>
 *
 * Every alert carries glyph + word + fill and the right live role;
 * every button variant is a measured fill from the compliant palette.
 */
