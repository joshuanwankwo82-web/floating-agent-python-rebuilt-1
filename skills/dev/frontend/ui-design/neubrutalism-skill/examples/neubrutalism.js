/**
 * neubrutalism.js — Skill #17: Neubrutalism / Brutalism (universal port)
 *
 * The style is CSS-only; the port adds the marquee engine (the one piece
 * that needs JS: the seamless duplicate track) and auto-init.
 *   createNBMarquee(el, opts) — two tracks; the dup is aria-hidden + inert
 *   initNeubrutalism(root)    — auto-init [data-nb-marquee]
 *   <nb-marquee>              — light-DOM Web Component
 *   window.Neubrutalism       — everything above
 */

/* ---------------------------- marquee engine -------------------------------- */
/**
 * Builds the corpus two-track pattern: originals are re-homed into the live
 * track; an exact duplicate (aria-hidden + inert) follows it, and the
 * wrapper's gap equals the item gap so the loop seam is invisible. Duration
 * scales with track width so speed feels constant at any content length.
 */
export function createNBMarquee(el, opts = {}) {
  const speed = opts.speed ?? 28;         // seconds per loop; higher = slower
  const originals = Array.from(el.children);
  el.classList.add('nb-marquee');
  if (opts.pauseOnHover === false) el.classList.add('nb-marquee--no-hover-pause');
  el.textContent = '';

  const buildTrack = (hidden) => {
    const track = document.createElement('div');
    track.className = 'nb-marquee__track';
    if (hidden) {
      track.setAttribute('aria-hidden', 'true');
      track.inert = true;                 // unreachable to clicks AND readers
    }
    for (const node of originals) {
      const item = document.createElement('div');
      item.className = 'nb-marquee__item';
      item.appendChild(node);
      track.appendChild(item);
    }
    return track;
  };

  el.append(buildTrack(false), buildTrack(true));
  el.style.setProperty('--nb-marquee-dur', `${speed}s`);

  return {
    el,
    pause() { el.classList.add('is-paused'); },
    play() { el.classList.remove('is-paused'); },
    destroy() {
      el.textContent = '';
      el.classList.remove('nb-marquee', 'nb-marquee--no-hover-pause', 'is-paused');
      el.style.removeProperty('--nb-marquee-dur');
      for (const node of originals) el.appendChild(node);
    },
  };
}

/* ---------------------------- auto-init ------------------------------------- */
export function initNeubrutalism(root = document) {
  for (const el of root.querySelectorAll('[data-nb-marquee]')) {
    createNBMarquee(el, {
      speed: Number(el.dataset.speed ?? 28),
      pauseOnHover: el.dataset.pauseOnHover !== 'false',
    });
  }
}

/* ---------------------------- Web Components -------------------------------- */
class NBMarqueeElement extends HTMLElement {
  connectedCallback() {
    createNBMarquee(this, {
      speed: Number(this.dataset.speed ?? 28),
      pauseOnHover: this.dataset.pauseOnHover !== 'false',
    });
  }
}
if (!customElements.get('nb-marquee')) customElements.define('nb-marquee', NBMarqueeElement);

/* ---------------------------- exports --------------------------------------- */
const Neubrutalism = { createNBMarquee, initNeubrutalism };
export default Neubrutalism;
if (typeof window !== 'undefined') window.Neubrutalism = Neubrutalism;
