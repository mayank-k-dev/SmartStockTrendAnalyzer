"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { useReducedMotionPref } from "@/hooks/useReducedMotionPref";

/**
 * Lightweight Three.js atmospheric obsidian & champagne-gold particle horizon.
 * Automatically respects prefers-reduced-motion, pauses when tab is hidden,
 * and falls back cleanly to CSS atmospheric gradients if WebGL is unavailable.
 */
export function HeroCanvas() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const reducedMotion = useReducedMotionPref();
  const [webglUnavailable, setWebglUnavailable] = useState(false);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "low-power",
      });
    } catch {
      // Fall back gracefully without throwing when WebGL is disabled
      queueMicrotask(() => setWebglUnavailable(true));
      return;
    }

    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || window.innerHeight;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);

    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(48, width / height, 0.1, 100);
    camera.position.set(0, 2.2, 8.5);
    camera.lookAt(0, 0, 0);

    // Build a restrained wave lattice representing equity volatility & trend planes
    const cols = 38;
    const rows = 24;
    const count = cols * rows;
    const positions = new Float32Array(count * 3);
    const baseY = new Float32Array(count);

    let idx = 0;
    for (let x = 0; x < cols; x++) {
      for (let z = 0; z < rows; z++) {
        const px = (x - cols / 2) * 0.42;
        const pz = (z - rows / 2) * 0.42;
        const py = Math.sin(px * 0.45) * 0.35 + Math.cos(pz * 0.5) * 0.25;
        positions[idx * 3] = px;
        positions[idx * 3 + 1] = py;
        positions[idx * 3 + 2] = pz;
        baseY[idx] = py;
        idx++;
      }
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));

    const material = new THREE.PointsMaterial({
      color: new THREE.Color("#d8b679"),
      size: 0.055,
      transparent: true,
      opacity: 0.58,
      depthWrite: false,
    });

    const points = new THREE.Points(geometry, material);
    scene.add(points);

    // Subtle hairline horizon curve
    const linePoints: THREE.Vector3[] = [];
    for (let i = 0; i <= 60; i++) {
      const t = (i / 60 - 0.5) * 14;
      linePoints.push(new THREE.Vector3(t, Math.sin(t * 0.4) * 0.5 + 0.3, -1.5));
    }
    const lineGeometry = new THREE.BufferGeometry().setFromPoints(linePoints);
    const lineMaterial = new THREE.LineBasicMaterial({
      color: new THREE.Color("#ead5ad"),
      transparent: true,
      opacity: 0.22,
    });
    const horizonLine = new THREE.Line(lineGeometry, lineMaterial);
    scene.add(horizonLine);

    let pointerX = 0;
    let pointerY = 0;
    const onPointerMove = (e: PointerEvent) => {
      if (reducedMotion) return;
      pointerX = (e.clientX / window.innerWidth - 0.5) * 0.65;
      pointerY = (e.clientY / window.innerHeight - 0.5) * 0.35;
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const onResize = () => {
      if (!container || !renderer) return;
      const w = container.clientWidth || window.innerWidth;
      const h = container.clientHeight || window.innerHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", onResize);

    // Render single calm frame when user prefers reduced motion
    if (reducedMotion) {
      renderer.render(scene, camera);
      return () => {
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("resize", onResize);
        geometry.dispose();
        material.dispose();
        lineGeometry.dispose();
        lineMaterial.dispose();
        renderer?.dispose();
      };
    }

    let rafId = 0;
    let elapsed = 0;
    let lastTime = performance.now();

    const animate = (now: number) => {
      rafId = window.requestAnimationFrame(animate);
      if (document.visibilityState === "hidden") {
        lastTime = now;
        return;
      }

      const delta = Math.min((now - lastTime) / 1000, 0.05);
      lastTime = now;
      elapsed += delta;

      const posAttr = geometry.getAttribute("position") as THREE.BufferAttribute;
      for (let i = 0; i < count; i++) {
        const px = posAttr.getX(i);
        const pz = posAttr.getZ(i);
        const wave =
          Math.sin(px * 0.45 + elapsed * 0.75) * 0.35 +
          Math.cos(pz * 0.5 + elapsed * 0.6) * 0.25;
        posAttr.setY(i, (baseY[i] + wave) * 0.55);
      }
      posAttr.needsUpdate = true;

      camera.position.x += (pointerX - camera.position.x) * 0.04;
      camera.position.y += (2.2 - pointerY - camera.position.y) * 0.04;
      camera.lookAt(0, 0, 0);

      renderer?.render(scene, camera);
    };

    rafId = window.requestAnimationFrame(animate);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("resize", onResize);
      geometry.dispose();
      material.dispose();
      lineGeometry.dispose();
      lineMaterial.dispose();
      renderer?.dispose();
    };
  }, [reducedMotion]);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 overflow-hidden"
    >
      {/* Atmospheric radial gold vignette */}
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 35%, rgba(200,164,100,0.16) 0%, rgba(16,18,24,0.35) 45%, rgba(6,6,8,0.96) 85%)",
        }}
      />
      {!webglUnavailable && (
        <div ref={containerRef} className="absolute inset-0 opacity-85" />
      )}
      <div className="bg-fintech-grid absolute inset-0 opacity-35" />
    </div>
  );
}
