/**
 * retro-futurism.js — Skill #18: Retro-Futurism Design UI (universal port)
 *
 *   createPhosphorTerminal(el, opts) — typed-CRT engine: real transcript for
 *     readers (sr-only), typed reveal for eyes; reduce = instant render
 *   createStarfield(el, opts) — aria-hidden twinkling dots (static under reduce)
 *   initRetro(root) — auto-init [data-retro-terminal] / [data-starfield]
 *   <retro-terminal> / <retro-starfield> — light-DOM Web Components
 *   window.RetroFuture — everything above
 */

/* ------------------------- phosphor terminal engine ------------------------- */
/**
 * Lines come from the element's children (one child = one line, in DOM
 * order). The engine: (1) captures the transcript, (2) renders it in full
 * to a visually-hidden live region, (3) builds an aria-hidden visual layer
 * and types it character by character (stagger 18ms ≈ the corpus typed feel),
 * (4) parks a solid block caret after the last character. Reduced motion
 * renders instantly — no typing, no flicker.
 */
export function createPhosphorTerminal(el, opts = {}) {
  const speed = opts.speed ?? 18;          // ms per character
  const amber = opts.amber ?? el.dataset.amber === 'true';
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const originals = Array.from(el.children);
  const transcript = originals.map((n) => n.textContent.trim());

  el.classList.add('rf-term');
  if (amber) el.classList.add('rf-term--amber');
  el.setAttribute('role', 'group');
  if (!el.hasAttribute('aria-label')) el.setAttribute('aria-label', 'CRT terminal');
  el.textContent = '';

  const bar = document.createElement('p');
  bar.className = 'rf-term__bar';
  bar.textContent = opts.title ?? el.dataset.title ?? '● tty0';
  el.appendChild(bar);

  // Full transcript, instantly available to assistive tech.
  const sr = document.createElement('div');
  sr.textContent = transcript.join('\n');
  sr.setAttribute('data-rf-transcript', '');
  Object.assign(sr.style, {
    position: 'absolute', width: '1px', height: '1px',
    overflow: 'hidden', clipPath: 'inset(50%)', whiteSpace: 'nowrap',
  });
  el.appendChild(sr);

  // Visual typing layer — decorative by definition, so aria-hidden.
  const body = document.createElement('div');
  body.className = 'rf-term__body';
  body.setAttribute('aria-hidden', 'true');
  el.appendChild(body);

  const caret = document.createElement('span');
  caret.className = 'rf-term__caret';
  caret.textContent = '';

  let timers = [];
  const clear = () => { timers.forEach(clearTimeout); timers = []; };

  const renderInstant = () => {
    body.textContent = '';
    for (const line of transcript) {
      const p = document.createElement('p');
      p.style.margin = '0 0 4px';
      p.textContent = line;
      body.appendChild(p);
    }
    body.appendChild(caret);
  };

  const type = () => {
    body.textContent = '';
    let delay = 0;
    transcript.forEach((line) => {
      const p = document.createElement('p');
      p.style.margin = '0 0 4px';
      body.appendChild(p);
      for (let i = 0; i < line.length; i++) {
        const ch = line[i];
        timers.push(setTimeout(() => {
          p.textContent += ch;
          if (p.nextElementSibling === null || true) p.after(caret);
        }, delay));
        delay += speed;
      }
      delay += 320;                        // inter-line pause
    });
  };

  if (reduce.matches || speed <= 0) renderInstant(); else type();
  const onReduce = () => { clear(); renderInstant(); };
  reduce.addEventListener?.('change', onReduce);

  return {
    el,
    destroy() {
      clear();
      reduce.removeEventListener?.('change', onReduce);
      el.textContent = '';
      el.classList.remove('rf-term', 'rf-term--amber');
      el.removeAttribute('role');
      for (const node of originals) el.appendChild(node);
    },
  };
}

/* ---------------------------- starfield ------------------------------------- */
/** Dots of light, aria-hidden, static under reduced motion (CSS kills it). */
export function createStarfield(el, opts = {}) {
  const count = opts.count ?? 70;
  const field = document.createElement('div');
  field.setAttribute('aria-hidden', 'true');
  field.setAttribute('data-starfield-inner', '');
  Object.assign(field.style, { position: 'absolute', inset: '0', overflow: 'hidden' });
  for (let i = 0; i < count; i++) {
    const star = document.createElement('span');
    star.className = 'rf__star';
    const size = Math.random() < 0.8 ? 1 : 2;
    Object.assign(star.style, {
      left: (Math.random() * 100).toFixed(2) + '%',
      top: (Math.random() * 62).toFixed(2) + '%',      // above the horizon band
      width: size + 'px',
      height: size + 'px',
      animationDelay: (Math.random() * 3).toFixed(2) + 's',
      animationDuration: (2 + Math.random() * 3).toFixed(2) + 's',
    });
    field.appendChild(star);
  }
  if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
  el.prepend(field);
  return { el, field };
}

/* ---------------------------- auto-init ------------------------------------- */
export function initRetro(root = document) {
  for (const el of root.querySelectorAll('[data-retro-terminal]')) {
    createPhosphorTerminal(el, {
      speed: Number(el.dataset.speed ?? 18),
      amber: el.dataset.amber === 'true',
      title: el.dataset.title,
    });
  }
  for (const el of root.querySelectorAll('[data-starfield]')) {
    createStarfield(el, { count: Number(el.dataset.count ?? 70) });
  }
}

/* ---------------------------- Web Components -------------------------------- */
class RetroTerminalElement extends HTMLElement {
  connectedCallback() {
    createPhosphorTerminal(this, {
      speed: Number(this.dataset.speed ?? 18),
      amber: this.dataset.amber === 'true',
      title: this.dataset.title,
    });
  }
}
class RetroStarfieldElement extends HTMLElement {
  connectedCallback() {
    this.setAttribute('aria-hidden', 'true');
    createStarfield(this, { count: Number(this.dataset.count ?? 70) });
  }
}
if (!customElements.get('retro-terminal')) customElements.define('retro-terminal', RetroTerminalElement);
if (!customElements.get('retro-starfield')) customElements.define('retro-starfield', RetroStarfieldElement);

/* ---------------------------- exports --------------------------------------- */
const RetroFuture = { createPhosphorTerminal, createStarfield, initRetro };
export default RetroFuture;
if (typeof window !== 'undefined') window.RetroFuture = RetroFuture;
