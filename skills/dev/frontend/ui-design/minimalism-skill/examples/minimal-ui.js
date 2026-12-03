/**
 * minimal-ui.js — minimalism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/minimal.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): the grey ladder (#595959 7.00:1 /
 * #767676 4.54:1; #999 banned at 2.85:1), LABEL-REQUIRED fields (an
 * aria-label can pass 4.1.2 yet fail 3.3.2 — visible labels only), icon
 * buttons still name themselves, borders #6e6e6e 3.88:1.
 *
 * Framework map: React → MinimalUI.tsx; plain HTML/Vue/Svelte/Angular →
 * <mn-field>, <mn-icon-button>, <mn-section>; imperative → initMinimal.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance an input as a minimalist text field. A visible label is REQUIRED —
 * the function refuses to ship placeholder-as-label.
 * @param {HTMLInputElement} input
 * @param {{id?: string}} [opts]
 */
export function createTextField(input, opts = {}) {
  const field = input.closest('.field') || input.parentElement;
  field.classList.add('field');
  const label = field.querySelector('label');
  if (!label) {
    console.warn('[minimal] TextField refused: a visible <label> is required (SC 3.3.2). Add one.');
  } else {
    if (opts.id || !input.id) input.id = input.id || opts.id || `field-${Math.random().toString(36).slice(2, 8)}`;
    label.setAttribute('for', input.id);
    input.setAttribute('aria-describedby', input.getAttribute('aria-describedby') || '');
  }
  return {
    el: input,
    destroy() {},
  };
}

/**
 * Enhance a button as an icon button. An accessible name is REQUIRED.
 * @param {HTMLButtonElement} button
 * @param {{label?: string, secondary?: boolean}} [opts]
 */
export function createIconButton(button, opts = {}) {
  button.classList.add('icon-btn');
  if (opts.secondary) button.classList.add('btn--secondary');
  const name = opts.label || button.getAttribute('aria-label') || button.textContent.trim();
  if (!name) {
    console.warn('[minimal] IconButton refused: an accessible name is required (4.1.2). Pass { label } or aria-label.');
  } else if (opts.label) {
    button.setAttribute('aria-label', opts.label);
  }
  return {
    el: button,
    destroy() { button.classList.remove('icon-btn'); },
  };
}

/**
 * Enhance a section (`.section`, `.section--alt` surface alternation).
 * @param {HTMLElement} el
 * @param {{alt?: boolean}} [opts]
 */
export function createSection(el, opts = {}) {
  el.classList.add('section');
  if (opts.alt) el.classList.add('section--alt');
  return { el, destroy() { el.classList.remove('section', 'section--alt'); } };
}

/** Auto-init: `[data-mn-field]`, `[data-mn-icon]`, `[data-mn-section]`. */
export function initMinimal(root = document) {
  root.querySelectorAll('[data-mn-field]').forEach((el) => createTextField(el));
  root.querySelectorAll('[data-mn-icon]').forEach((el) => createIconButton(el, { label: el.dataset.mnIcon || undefined }));
  root.querySelectorAll('[data-mn-section]').forEach((el) => createSection(el, { alt: el.hasAttribute('data-alt') }));
}

/* ---------------------------- Web Components ----------------------------- */

class MnFieldElement extends HTMLElement {
  connectedCallback() {
    // Light-DOM form association: the real <input> is authored inside.
    const input = this.querySelector('input') || this.querySelector('textarea');
    const label = this.querySelector('label');
    if (input && label) {
      this.classList.add('field');
      if (!input.id) input.id = `mn-field-${Math.random().toString(36).slice(2, 8)}`;
      label.setAttribute('for', input.id);
    } else {
      console.warn('[minimal] <mn-field> needs a <label> AND an <input> as children (label-required doctrine).');
    }
  }
}
class MnIconButtonElement extends HTMLElement {
  static get observedAttributes() { return ['label']; }
  connectedCallback() {
    if (!this.button) {
      this.button = document.createElement('button');
      this.button.type = 'button';
      while (this.firstChild) this.button.appendChild(this.firstChild);
      this.appendChild(this.button);
    }
    const label = this.getAttribute('label') || this.button.textContent.trim();
    if (!label) {
      console.warn('[minimal] <mn-icon-button> refused without a label attribute or text (4.1.2).');
    } else {
      this.button.setAttribute('aria-label', label);
    }
  }
  attributeChangedCallback() { this.connectedCallback(); }
}
class MnSectionElement extends HTMLElement {
  connectedCallback() {
    createSection(this, { alt: this.hasAttribute('alt') });
  }
}
if (!customElements.get('mn-field')) customElements.define('mn-field', MnFieldElement);
if (!customElements.get('mn-icon-button')) customElements.define('mn-icon-button', MnIconButtonElement);
if (!customElements.get('mn-section')) customElements.define('mn-section', MnSectionElement);

if (typeof window !== 'undefined') {
  window.MinimalUI = { createTextField, createIconButton, createSection, initMinimal, MnFieldElement, MnIconButtonElement, MnSectionElement };
}

/**
 * Usage (plain HTML — requires minimal.css):
 *
 *   <mn-field>
 *     <label for="email">Email</label>   <!-- visible label REQUIRED -->
 *     <input id="email" type="email" />
 *   </mn-field>
 *   <mn-icon-button label="Close">×</mn-icon-button>
 *
 * Refusal-with-warning beats silent failure: placeholder-only or unnamed
 * icon buttons are the exact 3.3.2/4.1.2 traps this skill bans.
 */
