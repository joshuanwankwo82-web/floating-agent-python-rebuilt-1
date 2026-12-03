/**
 * interactive-3d-models.js — Skill #21 model tier: load .glb / .gltf / .fbx
 *
 *   createModelScene(el, opts) — THREE.WebGLRenderer + GLTFLoader/FBXLoader:
 *     fit-normalized model (bbox → fit scale + centered), DPR capped at 2,
 *     paused offscreen + on hidden tab, dt clamped, drag-orbit with inertia,
 *     reduced-motion freezes auto-spin (drag still works), progress events,
 *     poster fallback on ANY failure (no WebGL, import failed, 404),
 *     full dispose (geometries, materials, textures) on destroy.
 *
 * Resolution strategy: this module has NO static imports. `import('three')`
 * and `import('three/addons/loaders/…')` resolve via your bundler (npm i
 * three) or via an <script type="importmap"> in the browser (see
 * model-viewer.html). If resolution or loading fails → poster fallback.
 * Events dispatched on el: 'i3d:model-progress' {pct,loaded,total},
 * 'i3d:model-ready', 'i3d:model-error' {reason}.
 *
 * FBX notes: FBXLoader needs the `fflate` mapping (it unzips binary FBX),
 * requires FBX ≥ 7.0 ASCII / ≥ 6400 binary, supports Lambert/Phong
 * materials, and files are typically centimeter-scale — the fit-normalize
 * below handles that. Mixamo exports land here; convert to .glb for
 * production when you can. Animations (gltf.animations / FBX clips) need an
 * AnimationMixer — deliberately out of scope for this tier.
 */

const REDUCE = '(prefers-reduced-motion: reduce)';
const prefersReduce = () => window.matchMedia(REDUCE).matches;
const clamp = (v, min, max) => Math.max(min, Math.min(max, v));

/* ------------------------- three.js resolution ------------------------------ */
async function loadThree() {
  return await import('three');                 /* bundler or import map */
}

async function loadLoader(kind) {
  if (kind === 'fbx')
    return await import('three/addons/loaders/FBXLoader.js');
  return await import('three/addons/loaders/GLTFLoader.js');
}

/* ------------------------- the model scene ---------------------------------- */
export function createModelScene(el, opts = {}) {
  const url = opts.url ?? el.dataset.i3dModel;
  if (!url) throw new Error('createModelScene: pass opts.url or data-i3d-model');
  const kind = opts.format
    ?? (/\.fbx($|\?)/i.test(url) ? 'fbx' : 'glb');   /* .glb/.gltf → GLTFLoader */
  const fit = opts.fit ?? 2.2;                  /* normalized max dimension */
  const label = opts.label ?? el.getAttribute('aria-label') ?? undefined;
  const spin = { on: opts.spin ?? !prefersReduce() };

  const emit = (type, detail) =>
    el.dispatchEvent(new CustomEvent(type, { detail, bubbles: true }));
  const progressEl = el.querySelector('[data-i3d-progress]');

  let disposed = false, ready = false, failed = false;
  let renderer, scene, camera, holder, raf = 0, visible = true, last = 0;
  let ax = 0, ay = 0, vy = 0.0045, vx = 0, vyD = 0, vxD = 0;
  let io = null, cleanup = [];

  const fail = (reason) => {
    if (failed || disposed) return;
    failed = true;
    if (opts.poster) {
      el.querySelectorAll('canvas').forEach((c) => c.remove());
      const img = new Image();
      img.src = opts.poster;
      img.alt = label || '';
      img.style.width = '100%';
      img.style.height = '100%';
      img.style.objectFit = 'contain';
      el.appendChild(img);
    }
    if (progressEl) progressEl.textContent = 'fallback';
    emit('i3d:model-error', { reason });
  };

  const resize = () => {
    if (!renderer || !el.clientWidth) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);   /* frame budget */
    renderer.setPixelRatio(dpr);
    renderer.setSize(el.clientWidth, el.clientHeight);
    camera.aspect = el.clientWidth / el.clientHeight;
    camera.updateProjectionMatrix();
  };

  const frame = (now) => {
    const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
    last = now;
    if (spin.on && !prefersReduce()) { ay += vy * dt * 60; ax += vx * dt * 60; }
    holder.rotation.y = ay;
    holder.rotation.x = clamp(ax, -1.2, 1.2);
    renderer.render(scene, camera);
    raf = visible && !document.hidden ? requestAnimationFrame(frame) : 0;
  };
  const wake = () => {
    if (!raf && ready && visible && !document.hidden) {
      last = 0; raf = requestAnimationFrame(frame);
    }
  };

  /* drag orbit + inertia (user-initiated — allowed under reduced motion) */
  let dragging = false, lx = 0, ly = 0;
  const onDown = (e) => {
    dragging = true; lx = e.clientX; ly = e.clientY;
    e.target.setPointerCapture?.(e.pointerId);
  };
  const onMove = (e) => {
    if (!dragging) return;
    vxD = (e.clientY - ly) * 0.005;
    vyD = (e.clientX - lx) * 0.005;
    ax = clamp(ax + vxD, -1.2, 1.2);
    ay += vyD;
    lx = e.clientX; ly = e.clientY;
    wake();
  };
  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    if (!prefersReduce()) {
      vx = clamp(vx + vxD, -0.06, 0.06);
      vy = clamp(vy + vyD, -0.06, 0.06);
    }
    vxD = 0; vyD = 0;
    wake();
  };
  const dragTarget = () => el.querySelector('canvas') ?? el;

  (async () => {
    try {
      const THREE = await loadThree();
      const { default: Loader } = await loadLoader(kind);
      if (disposed) return;

      scene = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
      camera.position.set(0, 0.4, 4.2);
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
      resize();
      const canvas = renderer.domElement;
      canvas.setAttribute('aria-hidden', 'true');
      el.appendChild(canvas);
      if (label) {
        el.setAttribute('role', 'img');
        el.setAttribute('aria-label', label);        /* WCAG 1.1.1 */
      }

      scene.add(new THREE.HemisphereLight(0xf2f4f8, 0x131a24, 1.4));
      const key = new THREE.DirectionalLight(0xffffff, 1.8);
      key.position.set(3, 4, 5);
      scene.add(key);

      holder = new THREE.Group();
      scene.add(holder);

      const loader = new Loader();
      loader.load(url, (gltf) => {
        if (disposed) return;
        const model = gltf.scene ?? gltf;            /* FBX returns a Group */
        /* fit-normalize: bbox → scale to `fit`, then center at origin
           (FBX files are cm-scale; glb are meters — both end up identical) */
        const box = new THREE.Box3().setFromObject(model);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        const maxDim = Math.max(size.x, size.y, size.z) || 1;
        const s = fit / maxDim;
        model.scale.setScalar(s);
        model.position.set(-center.x * s, -center.y * s, -center.z * s);
        holder.add(model);
        ready = true;
        if (progressEl) progressEl.remove();
        emit('i3d:model-ready', {});
        if (prefersReduce()) renderer.render(scene, camera); /* one still */
        else wake();
      }, (evt) => {
        const total = evt.total || 0;
        const pct = total ? Math.round((evt.loaded / total) * 100) : 0;
        if (progressEl) progressEl.textContent = pct ? pct + '%' : Math.round(evt.loaded / 1024) + ' KB';
        emit('i3d:model-progress', { pct, loaded: evt.loaded, total });
      }, (err) => fail('load: ' + (err?.message ?? err)));
    } catch (err) {
      fail('env: ' + (err?.message ?? err));         /* no three / no WebGL */
    }
  })();

  /* wire drag + lifecycle after the canvas exists (and for the poster case) */
  const wire = () => {
    const t = dragTarget();
    t.addEventListener('pointerdown', onDown);
    t.addEventListener('pointermove', onMove);
    t.addEventListener('pointerup', endDrag);
    t.addEventListener('pointercancel', endDrag);
    t.addEventListener('dragstart', (e) => e.preventDefault());
    cleanup.push(() => {
      t.removeEventListener('pointerdown', onDown);
      t.removeEventListener('pointermove', onMove);
      t.removeEventListener('pointerup', endDrag);
      t.removeEventListener('pointercancel', endDrag);
    });
  };
  wire();
  const mo = new MutationObserver(() => wire());
  mo.observe(el, { childList: true });
  cleanup.push(() => mo.disconnect());

  const onResize = () => { resize(); wake(); };
  window.addEventListener('resize', onResize, { passive: true });
  cleanup.push(() => window.removeEventListener('resize', onResize));
  const onVis = () => { if (!document.hidden) { last = 0; wake(); } };
  document.addEventListener('visibilitychange', onVis);
  cleanup.push(() => document.removeEventListener('visibilitychange', onVis));
  if ('IntersectionObserver' in window) {
    io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; } else wake();
    }, { threshold: 0.05 });
    io.observe(el);
    cleanup.push(() => io.disconnect());
  }

  const disposeModel = () => {
    holder?.traverse((o) => {
      o.geometry?.dispose?.();
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach((m) => {
        if (!m) return;
        for (const k in m) if (m[k]?.isTexture) m[k].dispose();
        m.dispose();
      });
    });
  };

  return {
    setSpin(on) { spin.on = !!on; wake(); },
    get spinning() { return spin.on; },
    destroy() {
      disposed = true;
      cleanup.forEach((fn) => fn());
      cleanup = [];
      if (raf) cancelAnimationFrame(raf);
      disposeModel();
      renderer?.dispose();
      el.querySelectorAll('canvas, img').forEach((c) => c.remove());
    },
  };
}

export default { createModelScene };
if (typeof window !== 'undefined') window.Interactive3DModels = { createModelScene };
