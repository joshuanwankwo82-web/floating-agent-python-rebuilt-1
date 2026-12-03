/**
 * clay-card.js — claymorphism, universal framework ports (vanilla + Web Component).
 *
 * Pairs with examples/clay.css (style source of truth — light-DOM WC).
 * Doctrine carried over (SKILL.md): ONE outer soft shadow + TWO hue-matched
 * inset shadows make the clay; the CTA fill is the patched #6C63FF-class
 * token with measured contrast; interactive clay really presses.
 *
 * Framework map: React → ClayCard.tsx; plain HTML/Vue/Svelte/Angular →
 * <clay-card>; imperative → createClayCard / initClay.
 */

/* ------------------------------ vanilla engine --------------------------- */

const VARIANTS = ['card', 'button', 'chip', 'pill', 'cta', 'accent'];

/**
 * Enhance an element as a clay surface.
 * @param {HTMLElement} el
 * @param {{variant?: string, accent?: string, interactive?: boolean}} [opts]
 */
export function createClayCard(el, opts = {}) {
  el.classList.add('clay');
  const variant = VARIANTS.includes(opts.variant) ? opts.variant : 'card';
  el.classList.add(`clay--${variant}`);
  if (variant === 'button' && opts.accent) el.classList.add('clay--button--cta');
  if (opts.accent) el.style.setProperty('--clay-accent', opts.accent);
  if (opts.interactive && !el.classList.contains('clay--button')) {
    el.classList.add('clay--interactive');
    if (el.tagName !== 'A' && el.tagName !== 'BUTTON' && !el.hasAttribute('tabindex')) {
      el.setAttribute('tabindex', '0');
    }
  }
  return {
    el,
    destroy() {
      el.classList.remove('clay', ...VARIANTS.map((v) => `clay--${v}`), 'clay--button--cta', 'clay--interactive');
      el.style.removeProperty('--clay-accent');
    },
  };
}

/** Auto-init every `[data-clay]` element under `root`. */
export function initClay(root = document) {
  return Array.from(root.querySelectorAll('[data-clay]')).map((el) =>
    createClayCard(el, {
      variant: el.dataset.clay || undefined,
      accent: el.dataset.accent,
      interactive: el.hasAttribute('data-interactive'),
    }),
  );
}

/* ---------------------------- Web Component ------------------------------ */

class ClayCardElement extends HTMLElement {
  static get observedAttributes() {
    return ['variant', 'accent', 'interactive'];
  }
  connectedCallback() {
    this.apply();
  }
  attributeChangedCallback() {
    this.apply();
  }
  apply() {
    // Keep it a real button when the author asks for a clay button.
    if (this.getAttribute('variant') === 'button' && !this.button) {
      this.button = document.createElement('button');
      this.button.type = 'button';
      while (this.firstChild) this.button.appendChild(this.firstChild);
      this.appendChild(this.button);
    }
    createClayCard(this.button || this, {
      variant: this.getAttribute('variant') || 'card',
      accent: this.getAttribute('accent') || undefined,
      interactive: this.hasAttribute('interactive'),
    });
  }
}

if (!customElements.get('clay-card')) {
  customElements.define('clay-card', ClayCardElement);
}

if (typeof window !== 'undefined') {
  window.ClayUI = { createClayCard, initClay, ClayCardElement };
}

/**
 * Usage (plain HTML — requires clay.css):
 *
 *   <clay-card variant="card">
 *     <h3>Squishy panel</h3>
 *     <p>One outer shadow, two hue-matched insets.</p>
 *   </clay-card>
 *   <clay-card variant="button" accent="#6C63FF">Press me</clay-card>
 */
