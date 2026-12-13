import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "@/contexts/ReducedMotionContext";

export function HeroScene() {
  const containerRef = useRef<HTMLDivElement>(null);
  const { reducedMotion } = useReducedMotion();
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    if (reducedMotion) {
      setFallback(true);
      return;
    }

    const container = containerRef.current;
    if (!container) return;

    let animId = 0;
    let disposed = false;
    let cleanupFn: (() => void) | null = null;

    void (async () => {
      try {
        const THREE = await import("three");
        if (disposed || !container) return;

        const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "low-power" });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(container.clientWidth, container.clientHeight);
        container.innerHTML = "";
        container.appendChild(renderer.domElement);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(
          45,
          container.clientWidth / Math.max(container.clientHeight, 1),
          0.1,
          100
        );
        camera.position.z = 11;

        const ambient = new THREE.AmbientLight(0xffffff, 0.9);
        scene.add(ambient);
        const dirLight = new THREE.DirectionalLight(0xe0e7ff, 1.3);
        dirLight.position.set(5, 8, 10);
        scene.add(dirLight);

        const palette = [0x4338ca, 0x0d9488, 0x6366f1, 0xd97706, 0x14b8a6];
        interface FloatingMesh {
          mesh: import("three").Mesh;
          baseX: number;
          baseY: number;
          speed: number;
          phase: number;
        }
        const items: FloatingMesh[] = [];
        const sphereGeo = new THREE.SphereGeometry(1, 24, 24);
        const icoGeo = new THREE.IcosahedronGeometry(0.9, 1);

        // Keep mesh count <= 22 (well under 40 limit)
        for (let i = 0; i < 18; i++) {
          const mat = new THREE.MeshPhysicalMaterial({
            color: palette[i % palette.length],
            transparent: true,
            opacity: 0.42 + (i % 3) * 0.14,
            roughness: 0.25,
            metalness: 0.05,
            clearcoat: 0.6,
          });
          const mesh = new THREE.Mesh(i % 4 === 0 ? icoGeo : sphereGeo, mat);
          const scale = 0.32 + (i % 5) * 0.22;
          mesh.scale.setScalar(scale);
          const x = ((i % 6) - 2.5) * 2.4 + Math.sin(i * 1.7) * 0.6;
          const y = (Math.floor(i / 6) - 1) * 2.5 + Math.cos(i * 1.3) * 0.5;
          const z = -2 + (i % 4) * 1.1;
          mesh.position.set(x, y, z);
          scene.add(mesh);
          items.push({ mesh, baseX: x, baseY: y, speed: 0.4 + (i % 4) * 0.15, phase: i * 0.8 });
        }

        let targetX = 0;
        let targetY = 0;
        const onPointerMove = (e: PointerEvent) => {
          const nx = (e.clientX / Math.max(window.innerWidth, 1) - 0.5) * 2;
          const ny = (e.clientY / Math.max(window.innerHeight, 1) - 0.5) * 2;
          targetX = nx * 0.7;
          targetY = -ny * 0.5;
        };
        window.addEventListener("pointermove", onPointerMove, { passive: true });

        const onResize = () => {
          if (!container) return;
          camera.aspect = container.clientWidth / Math.max(container.clientHeight, 1);
          camera.updateProjectionMatrix();
          renderer.setSize(container.clientWidth, container.clientHeight);
        };
        window.addEventListener("resize", onResize);

        const clock = new THREE.Clock();
        const renderLoop = () => {
          if (disposed) return;
          animId = requestAnimationFrame(renderLoop);
          if (document.hidden) return;
          const t = clock.getElapsedTime();
          for (const item of items) {
            item.mesh.position.y = item.baseY + Math.sin(t * item.speed + item.phase) * 0.38;
            item.mesh.position.x = item.baseX + Math.cos(t * item.speed * 0.7 + item.phase) * 0.22;
            item.mesh.rotation.x += 0.0025;
            item.mesh.rotation.y += 0.003;
          }
          camera.position.x += (targetX - camera.position.x) * 0.04;
          camera.position.y += (targetY - camera.position.y) * 0.04;
          camera.lookAt(0, 0, 0);
          renderer.render(scene, camera);
        };
        renderLoop();

        cleanupFn = () => {
          cancelAnimationFrame(animId);
          window.removeEventListener("pointermove", onPointerMove);
          window.removeEventListener("resize", onResize);
          sphereGeo.dispose();
          icoGeo.dispose();
          items.forEach((it) => (it.mesh.material as import("three").Material).dispose());
          renderer.dispose();
        };
      } catch {
        setFallback(true);
      }
    })();

    return () => {
      disposed = true;
      cleanupFn?.();
    };
  }, [reducedMotion]);

  if (fallback || reducedMotion) {
    return (
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 overflow-hidden bg-gradient-to-br from-indigo-950 via-slate-900 to-teal-950 opacity-95"
      >
        <div className="absolute -left-24 -top-24 h-80 w-80 rounded-full bg-indigo-500/25 blur-3xl" />
        <div className="absolute right-10 top-1/4 h-96 w-96 rounded-full bg-teal-500/20 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 h-72 w-72 rounded-full bg-amber-500/15 blur-3xl" />
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 overflow-hidden"
    />
  );
}
