/**
 * glass-card.js — glassmorphism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/glass.css (the style source of truth — light-DOM by
 * design; a shadow-DOM port would inline that stylesheet). Framework map:
 *   - React: use GlassCard.tsx (state lives in React)
 *   - Plain HTML / Vue / Svelte / Angular: use <glass-card> below
 *   - Imperative code: use the exported engine (createGlassCard / initGlass)
 *
 * Doctrine carried over (SKILL.md): tint + blur are TOKENS, text sits on a
 * scrim or outside the glass, interactivity is real (focus ring, hover),
 * `prefers-reduced-transparency` falls back to solid surfaces.
 */

/* ------------------------------ vanilla engine --------------------------- */

/**
 * Enhance an element as a glass card.
 * @param {HTMLElement} el - host element (gets .glass + variant classes)
 * @param {{variant?: 'surface'|'subtle'|'interactive', tint?: string, blur?: number}} [opts]
 */
export function createGlassCard(el, opts = {}) {
  el.classList.add('glass');
  if (opts.variant && opts.variant !== 'surface') {
    el.classList.add(`glass--${opts.variant}`);
  }
  if (opts.tint) el.style.setProperty('--glass-tint', opts.tint);
  if (opts.blur) el.style.setProperty('--glass-blur', `${opts.blur}px`);
  // Interactivity is real: a glass surface that looks pressable must BE
  // pressable — focusable, operable, focus-visible ring (the CSS carries it).
  if (el.classList.contains('glass--interactive') && !el.hasAttribute('tabindex') &&
      el.tagName !== 'A' && el.tagName !== 'BUTTON') {
    el.setAttribute('tabindex', '0');
  }
  return {
    el,
    destroy() {
      el.classList.remove('glass', 'glass--surface', 'glass--subtle', 'glass--interactive');
      el.style.removeProperty('--glass-tint');
      el.style.removeProperty('--glass-blur');
    },
  };
}

/** Auto-init every `[data-glass]` element under `root`. */
export function initGlass(root = document) {
  const cards = [];
  root.querySelectorAll('[data-glass]').forEach((el) => {
    const variant = el.dataset.glass || 'surface';
    cards.push(createGlassCard(el, { variant, tint: el.dataset.tint, blur: Number(el.dataset.blur) || undefined }));
  });
  return cards;
}

/* ---------------------------- Web Component ------------------------------ */

class GlassCardElement extends HTMLElement {
  static get observedAttributes() {
    return ['variant', 'tint', 'blur'];
  }
  connectedCallback() {
    this.apply();
  }
  attributeChangedCallback() {
    this.apply();
  }
  apply() {
    createGlassCard(this, {
      variant: this.getAttribute('variant') || 'surface',
      tint: this.getAttribute('tint') || undefined,
      blur: Number(this.getAttribute('blur')) || undefined,
    });
  }
}

if (!customElements.get('glass-card')) {
  customElements.define('glass-card', GlassCardElement);
}

/* --------------------- plain-script global namespace ---------------------- */

if (typeof window !== 'undefined') {
  window.GlassUI = { createGlassCard, initGlass, GlassCardElement };
}

/**
 * Usage (plain HTML — requires glass.css on the page):
 *
 *   <script type="module" src="examples/glass-card.js"></script>
 *
 *   <glass-card variant="interactive" tint="215, 80%, 60%" blur="18">
 *     <h3>Frosted panel</h3>
 *     <p>Content sits on a scrim; the blur is behind it.</p>
 *   </glass-card>
 *
 * React/Vue/Svelte/Angular render the same tag; React users can prefer
 * GlassCard.tsx and pass props instead of attributes.
 */
