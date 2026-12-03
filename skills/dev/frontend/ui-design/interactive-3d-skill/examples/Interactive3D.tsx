/**
 * Interactive3D.tsx — Skill #21: Interactive 3D Websites (React port)
 *
 * Same semantics as the vanilla port: camera inputs enter CSS as custom
 * properties (one style write per change — never per-frame React state),
 * DOM carries content, canvas carries spectacle, reduced-motion freezes
 * auto-motion but keeps user-initiated drag.
 */
import {
  useEffect, useRef, useState,
  type CSSProperties, type ReactNode,
} from 'react';

const REDUCE = '(prefers-reduced-motion: reduce)';
const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));

/** Live prefers-reduced-motion subscription (mirrors the vanilla helper). */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(REDUCE);
    const onChange = () => setReduced(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return reduced;
}

/** The scene root: room gradient + one camera. Tilt/origin are CSS vars. */
export function Scene3D({
  parallax = false, stars = 0, className = '', style,
  children,
}: {
  parallax?: boolean;
  stars?: number;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !parallax) return;
    const onMove = (e: PointerEvent) => {
      if (window.matchMedia(REDUCE).matches) return;
      const r = el.getBoundingClientRect();
      const nx = (e.clientX - r.left) / r.width;
      const ny = (e.clientY - r.top) / r.height;
      const s = el.style;
      s.setProperty('--i3d-tilt-y', ((nx - 0.5) * 12).toFixed(2));
      s.setProperty('--i3d-tilt-x', ((0.5 - ny) * 12).toFixed(2));
      s.setProperty('--i3d-px', (nx * 100).toFixed(1) + '%');
      s.setProperty('--i3d-py', (ny * 100).toFixed(1) + '%');
    };
    el.addEventListener('pointermove', onMove, { passive: true });
    return () => el.removeEventListener('pointermove', onMove);
  }, [parallax]);
  return (
    <div ref={ref} className={`i3d__stage3d ${className}`.trim()} style={style}>
      {stars > 0 && <Starfield count={stars} />}
      {children}
    </div>
  );
}

/** Decorative starfield — aria-hidden, paused under reduced motion via CSS. */
export function Starfield({ count = 90 }: { count?: number }) {
  const [dots] = useState(() =>
    Array.from({ length: count }, (_, i) => ({
      id: i,
      size: Math.random() * 2 + 1,
      top: Math.random() * 100,
      left: Math.random() * 100,
      dur: Math.random() * 4 + 2.5,
    })),
  );
  return (
    <div className="i3d-stars" aria-hidden="true">
      {dots.map((d) => (
        <span
          key={d.id}
          className="i3d-star"
          style={{
            width: d.size, height: d.size, top: `${d.top}%`, left: `${d.left}%`,
            animationDuration: `${d.dur}s`,
          }}
        />
      ))}
    </div>
  );
}

/**
 * Scroll-driven camera: track 260vh, sticky viewport, eased progress written
 * to --i3d-progress (rAF self-stops when damping settles — render-on-demand).
 * The CSS keyframes consume the var; React never re-renders per frame.
 */
export function ScrollStage({ children }: { children?: ReactNode }) {
  const trackRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const track = trackRef.current;
    if (!track) return;
    const world = track.querySelector<HTMLElement>('.i3d-scroll__world');
    if (!world) return;
    let target = 0, progress = 0, raf = 0, visible = true;
    const measure = () => {
      const rect = track.getBoundingClientRect();
      const span = rect.height - window.innerHeight;
      target = span > 0 ? clamp(-rect.top / span, 0, 1) : 0;
    };
    const paint = () => track.style.setProperty('--i3d-progress', progress.toFixed(4));
    const frame = () => {
      progress += (target - progress) * 0.085;
      if (Math.abs(target - progress) < 0.0005) { progress = target; paint(); raf = 0; return; }
      paint();
      raf = requestAnimationFrame(frame);
    };
    const wake = () => {
      if (!visible || document.hidden || raf) return;
      raf = requestAnimationFrame(frame);
    };
    const onScroll = () => {
      measure();
      if (window.matchMedia(REDUCE).matches) { progress = target; paint(); return; } /* snap */
      wake();
    };
    measure(); paint();
    window.addEventListener('scroll', onScroll, { passive: true });
    const io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; } else wake();
    }, { threshold: 0.02 });
    io.observe(track);
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (raf) cancelAnimationFrame(raf);
      io.disconnect();
    };
  }, []);
  return (
    <div ref={trackRef} className="i3d-scroll">
      <div className="i3d-scroll__view">{children}</div>
    </div>
  );
}

export interface OrbitGalleryProps {
  /** Card contents; each becomes one cell (keep text as real HTML). */
  items: { name: string; body: ReactNode }[];
  /** Accessible label for the carousel region. */
  label?: string;
}

/**
 * desandro carousel: cell i = rotateY(i·360/n) translateZ(r), ring =
 * translateZ(-r) rotateY(turn). prev/next buttons + arrow keys are the
 * non-drag alternative (WCAG 2.5.7); a polite live region announces position.
 */
export function OrbitGallery({ items, label = 'carousel' }: OrbitGalleryProps) {
  const ringRef = useRef<HTMLDivElement>(null);
  const [index, setIndex] = useState(0);
  const n = items.length;
  useEffect(() => {
    const ring = ringRef.current;
    if (!ring) return;
    ring.querySelectorAll<HTMLElement>('.i3d-orbit__cell').forEach((cell, i) =>
      cell.style.setProperty('--i3d-i', String(i)));
  }, [n]);
  const goTo = (i: number) => {
    const next = ((i % n) + n) % n;
    setIndex(next);
    ringRef.current?.style.setProperty('--i3d-turn', String(-next * (360 / n)));
  };
  return (
    <div
      className="i3d-orbit"
      role="group"
      aria-roledescription="carousel"
      aria-label={label}
      onKeyDown={(e) => {
        if (e.key === 'ArrowRight') { e.preventDefault(); goTo(index + 1); }
        if (e.key === 'ArrowLeft') { e.preventDefault(); goTo(index - 1); }
      }}
      style={{ '--i3d-n': n } as CSSProperties}
    >
      <div ref={ringRef} className="i3d-orbit__ring">
        {items.map((item, i) => (
          <div
            key={item.name}
            className="i3d-orbit__cell"
            data-i3d-name={item.name}
            style={{ '--i3d-i': i } as CSSProperties}
          >
            <div className="i3d-card" style={{ width: '100%', height: '100%' }}>
              <div className="i3d-hud">{`0${i + 1}`}</div>
              <h3>{item.name}</h3>
              {item.body}
            </div>
          </div>
        ))}
      </div>
      <p className="i3d-orbit__status" aria-live="polite">
        {`Slide ${index + 1} of ${n}: ${items[index].name}`}
      </p>
      <div className="i3d-orbit__controls">
        <button type="button" className="i3d-btn i3d-btn--ghost" onClick={() => goTo(index - 1)}>←</button>
        <button type="button" className="i3d-btn i3d-btn--ghost" onClick={() => goTo(index + 1)}>→</button>
      </div>
    </div>
  );
}

export interface Canvas3DProps {
  /** 'torus' (default) or 'cube'. */
  shape?: 'torus' | 'cube';
  /** Accessible name; canvas gets role="img" (WCAG 1.1.1). */
  label?: string;
  /** Auto-spin (dies under reduced motion; drag still works). */
  spin?: boolean;
}

/**
 * Tier 2: software 3D projection on a 2D canvas — zero dependencies.
 * DPR capped at 2, paused offscreen (IntersectionObserver) + on hidden tab,
 * dt clamped after stalls, drag orbit with inertia.
 */
export function Canvas3D({ shape = 'torus', label, spin = true }: Canvas3DProps) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const spinRef = useRef(spin);
  spinRef.current = spin;
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const el = wrapRef.current, canvas = canvasRef.current;
    if (!el || !canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const dprCap = 2;                                   /* frame budget */
    let W = 0, H = 0, raf = 0, visible = true, last = 0;
    let ax = -0.45, ay = 0, vy = 0.0045, vx = 0;
    let vyD = 0, vxD = 0;

    const verts: number[][] = [], edges: number[][] = [];
    if (shape === 'cube') {
      for (let i = 0; i < 8; i++) verts.push([i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1]);
      for (let a = 0; a < 8; a++) for (let b = a + 1; b < 8; b++) {
        const d = a ^ b; if (d === 1 || d === 2 || d === 4) edges.push([a, b]);
      }
    } else {
      const R = 1.0, r = 0.42, N = 26, M = 13;
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
        const u = i / N * Math.PI * 2, v = j / M * Math.PI * 2;
        verts.push([(R + r * Math.cos(v)) * Math.cos(u), r * Math.sin(v), (R + r * Math.cos(v)) * Math.sin(u)]);
      }
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++)
        edges.push([i * M + j, i * M + (j + 1) % M], [i * M + j, ((i + 1) % N) * M + j]);
    }

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, dprCap);
      W = el.clientWidth; H = el.clientHeight;
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const draw = () => {
      ctx!.clearRect(0, 0, W, H);
      const cx = W / 2, cy = H / 2, f = Math.min(W, H) * 1.15;
      const cA = Math.cos(ax), sA = Math.sin(ax), cB = Math.cos(ay), sB = Math.sin(ay);
      const proj = verts.map(([x, y, z]) => {
        const y1 = y * cA - z * sA, z1 = y * sA + z * cA;
        const x2 = x * cB + z1 * sB, z2 = -x * sB + z1 * cB;
        const p = f / (f + z2 * 90);
        return [cx + x2 * p * 78, cy + y1 * p * 78, z2];
      });
      const css = getComputedStyle(document.documentElement);
      const ink = css.getPropertyValue('--i3d-ink').trim() || '#f2f4f8';
      const accent = css.getPropertyValue('--i3d-accent').trim() || '#7dd3fc';
      ctx!.lineWidth = 1.1;
      for (const [a, b] of edges) {
        const t = clamp(((proj[a][2] + proj[b][2]) / 2 + 1.5) / 3, 0, 1);
        ctx!.strokeStyle = t > 0.55 ? accent : ink;
        ctx!.globalAlpha = 0.14 + t * 0.62;
        ctx!.beginPath();
        ctx!.moveTo(proj[a][0], proj[a][1]);
        ctx!.lineTo(proj[b][0], proj[b][1]);
        ctx!.stroke();
      }
      ctx!.globalAlpha = 1;
    };

    const frame = (now: number) => {
      const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
      last = now;
      if (spinRef.current && !reduced) { ay += vy * dt * 60; ax += vx * dt * 60; }
      ay += vyD; vyD = 0;
      ax += vxD; vxD = 0;
      draw();
      raf = visible && !document.hidden ? requestAnimationFrame(frame) : 0;
    };
    const wake = () => {
      if (!raf && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(frame); }
    };

    let dragging = false, lx = 0, ly = 0;
    const onDown = (e: PointerEvent) => {
      dragging = true; lx = e.clientX; ly = e.clientY;
      canvas.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging) return;
      vxD = (e.clientY - ly) * 0.005;
      vyD = (e.clientX - lx) * 0.005;
      lx = e.clientX; ly = e.clientY;
      wake();
    };
    const onUp = () => { dragging = false; wake(); };
    canvas.addEventListener('pointerdown', onDown);
    canvas.addEventListener('pointermove', onMove);
    canvas.addEventListener('pointerup', onUp);
    canvas.addEventListener('pointercancel', onUp);

    const onResize = () => { resize(); draw(); };
    window.addEventListener('resize', onResize, { passive: true });
    const io = new IntersectionObserver((entries) => {
      visible = entries[0].isIntersecting;
      if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; } else wake();
    }, { threshold: 0.05 });
    io.observe(el);
    draw();
    return () => {
      canvas.removeEventListener('pointerdown', onDown);
      canvas.removeEventListener('pointermove', onMove);
      canvas.removeEventListener('pointerup', onUp);
      canvas.removeEventListener('pointercancel', onUp);
      window.removeEventListener('resize', onResize);
      if (raf) cancelAnimationFrame(raf);
      io.disconnect();
    };
  }, [shape, reduced]);

  return (
    <div ref={wrapRef} className="i3d-canvas">
      {label ? (
        <canvas ref={canvasRef} role="img" aria-label={label} />
      ) : (
        <canvas ref={canvasRef} aria-hidden="true" />
      )}
    </div>
  );
}

/**
 * Tier 3 (WebGL): the Three.js pattern, kept out of the demo bundle.
 * `three` is a peer dependency — dynamic-import it only when this mounts,
 * cap DPR, honor reduced motion, and ALWAYS render a static poster fallback
 * for no-WebGL / context-loss / crawlers. Requires: npm i three @types/three.
 */
export function WebGLScene({ poster, label }: { poster: string; label: string }) {
  const mountRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let disposed = false;
    (async () => {
      try {
        const THREE = await import('three');           /* lazy — content first */
        const mount = mountRef.current;
        if (!mount || disposed) return;
        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));  /* DPR cap */
        renderer.setSize(mount.clientWidth, mount.clientHeight);
        mount.appendChild(renderer.domElement);
        /* …scene, camera, lights, mesh per your model; rotation.y += 0.004 in
           useFrame-style loop ONLY while visible; reduced-motion renders once. */
        renderer.dispose();
      } catch {
        if (!disposed) setFailed(true);                /* no WebGL → poster */
      }
    })();
    return () => { disposed = true; };
  }, []);
  return (
    <div className="i3d-canvas">
      {failed ? (
        <img src={poster} alt={label} width="100%" />
      ) : (
        <div ref={mountRef} role="img" aria-label={label} />
      )}
    </div>
  );
}

export interface ModelSceneProps {
  /** Model URL: .glb/.gltf → GLTFLoader, .fbx → FBXLoader. */
  url: string;
  /** Static fallback (poster image / inline SVG) for no-WebGL + load errors. */
  poster?: string;
  /** Accessible name — the wrapper gets role="img" + aria-label (WCAG 1.1.1). */
  label?: string;
  /** Auto-spin (dies under reduced motion; drag still works). Default: true */
  spin?: boolean;
  /** Normalized max dimension of the model bbox. Default: 2.2 */
  fit?: number;
}

/**
 * Model tier (glb/gltf/fbx): lazy `import('three')` + GLTFLoader/FBXLoader
 * (requires `three` as a peer dependency, or an import map — see
 * model-viewer.html). Fit-normalizes the model (FBX cm-scale and glb
 * meters both land identically), DPR ≤ 2, pause offscreen + hidden tab,
 * dt clamp, drag orbit with inertia, polite progress text, poster fallback
 * on any failure, and a full dispose (geometries/materials/textures).
 */
export function ModelScene({
  url, poster, label, spin = true, fit = 2.2,
}: ModelSceneProps) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [status, setStatus] = useState('loading…');
  const spinRef = useRef(spin);
  spinRef.current = spin;
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    let disposed = false;
    let cleanup: (() => void) | null = null;
    (async () => {
      try {
        const THREE = await import('three');
        const isFbx = /\.fbx($|\?)/i.test(url);
        const { default: Loader } = isFbx
          ? await import('three/addons/loaders/FBXLoader.js')
          : await import('three/addons/loaders/GLTFLoader.js');
        const mount = wrapRef.current;
        if (!mount || disposed) return;

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 100);
        camera.position.set(0, 0.4, 4.2);
        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(mount.clientWidth, mount.clientHeight);
        const canvas = renderer.domElement;
        canvas.setAttribute('aria-hidden', 'true');
        mount.appendChild(canvas);
        if (label) {
          mount.setAttribute('role', 'img');
          mount.setAttribute('aria-label', label);
        }
        scene.add(new THREE.HemisphereLight(0xf2f4f8, 0x131a24, 1.4));
        const key = new THREE.DirectionalLight(0xffffff, 1.8);
        key.position.set(3, 4, 5);
        scene.add(key);
        const holder = new THREE.Group();
        scene.add(holder);

        let raf = 0, visible = true, last = 0;
        let ax = 0, ay = 0, vy = 0.0045, vx = 0, vyD = 0, vxD = 0;
        const frame = (now: number) => {
          const dt = last ? Math.min((now - last) / 1000, 1 / 30) : 1 / 60;
          last = now;
          if (spinRef.current && !reduced) { ay += vy * dt * 60; ax += vx * dt * 60; }
          holder.rotation.y = ay;
          holder.rotation.x = clamp(ax, -1.2, 1.2);
          renderer.render(scene, camera);
          raf = visible && !document.hidden ? requestAnimationFrame(frame) : 0;
        };
        const wake = () => {
          if (!raf && visible && !document.hidden) { last = 0; raf = requestAnimationFrame(frame); }
        };
        let dragging = false, lx = 0, ly = 0;
        const onDown = (e: PointerEvent) => {
          dragging = true; lx = e.clientX; ly = e.clientY;
          canvas.setPointerCapture(e.pointerId);
        };
        const onMove = (e: PointerEvent) => {
          if (!dragging) return;
          vxD = (e.clientY - ly) * 0.005; vyD = (e.clientX - lx) * 0.005;
          ax = clamp(ax + vxD, -1.2, 1.2); ay += vyD;
          lx = e.clientX; ly = e.clientY;
          wake();
        };
        const endDrag = () => {
          if (!dragging) return;
          dragging = false;
          if (!reduced) { vx = clamp(vx + vxD, -0.06, 0.06); vy = clamp(vy + vyD, -0.06, 0.06); }
          vxD = 0; vyD = 0;
          wake();
        };
        canvas.addEventListener('pointerdown', onDown);
        canvas.addEventListener('pointermove', onMove);
        canvas.addEventListener('pointerup', endDrag);
        canvas.addEventListener('pointercancel', endDrag);
        const onResize = () => {
          renderer.setSize(mount.clientWidth, mount.clientHeight);
          camera.aspect = mount.clientWidth / mount.clientHeight;
          camera.updateProjectionMatrix();
          wake();
        };
        window.addEventListener('resize', onResize, { passive: true });
        const io = new IntersectionObserver((entries) => {
          visible = entries[0].isIntersecting;
          if (!visible && raf) { cancelAnimationFrame(raf); raf = 0; } else wake();
        }, { threshold: 0.05 });
        io.observe(mount);

        new Loader().load(url, (gltf) => {
          if (disposed) return;
          const model = gltf.scene ?? gltf;
          const box = new THREE.Box3().setFromObject(model);
          const size = box.getSize(new THREE.Vector3());
          const center = box.getCenter(new THREE.Vector3());
          const s = fit / (Math.max(size.x, size.y, size.z) || 1);
          model.scale.setScalar(s);
          model.position.set(-center.x * s, -center.y * s, -center.z * s);
          holder.add(model);
          setStatus('ready — drag to orbit');
          if (reduced) renderer.render(scene, camera); else wake();
        }, (evt) => {
          setStatus(evt.total
            ? `${Math.round((evt.loaded / evt.total) * 100)}%`
            : `${Math.round(evt.loaded / 1024)} KB`);
        }, (err) => {
          if (!disposed) setFailed('load: ' + String(err));
        });

        cleanup = () => {
          canvas.removeEventListener('pointerdown', onDown);
          canvas.removeEventListener('pointermove', onMove);
          canvas.removeEventListener('pointerup', endDrag);
          canvas.removeEventListener('pointercancel', endDrag);
          window.removeEventListener('resize', onResize);
          if (raf) cancelAnimationFrame(raf);
          io.disconnect();
          holder.traverse((o: { geometry?: { dispose?(): void }; material?: unknown }) => {
            o.geometry?.dispose?.();
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            (mats as Array<Record<string, unknown> | undefined>).forEach((m) => {
              if (!m) return;
              for (const k in m) if ((m[k] as { isTexture?: boolean })?.isTexture) (m[k] as { dispose(): void }).dispose();
              (m as { dispose(): void }).dispose();
            });
          });
          renderer.dispose();
          canvas.remove();
        };
      } catch (err) {
        if (!disposed) setFailed('env: ' + String(err));
      }
    })();
    return () => { disposed = true; cleanup?.(); };
  }, [url, label, fit, reduced]);

  return (
    <div className="i3d-canvas">
      {failed && poster ? (
        <img src={poster} alt={label ?? ''} width="100%" />
      ) : (
        <div ref={wrapRef} style={{ position: 'absolute', inset: 0 }} />
      )}
      <p className="i3d-canvas__tag i3d-hud" aria-live="polite">
        {failed ? `fallback — ${failed}` : status}
      </p>
    </div>
  );
}
