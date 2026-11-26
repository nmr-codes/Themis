"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";

interface JusticeScalesCanvasProps {
  tiltTarget?: number; // Target tilt angle in radians (-0.25 to +0.25)
  interactive?: boolean;
  className?: string;
}

// Safely probe WebGL capability on a throwaway offscreen canvas
function probeWebGLSupport(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const testCanvas = document.createElement("canvas");
    const gl =
      testCanvas.getContext("webgl2") ||
      testCanvas.getContext("webgl") ||
      testCanvas.getContext("experimental-webgl");
    return !!gl;
  } catch {
    return false;
  }
}

export default function JusticeScalesCanvas({
  tiltTarget = 0,
  interactive = true,
  className = "",
}: JusticeScalesCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [isSupported, setIsSupported] = useState(true);
  const [isLoaded, setIsLoaded] = useState(false);

  // Store tiltTarget in a ref so the animation loop reads it without re-mounting the WebGL context
  const tiltRef = useRef(tiltTarget);
  useEffect(() => {
    tiltRef.current = tiltTarget;
  }, [tiltTarget]);

  const interactiveRef = useRef(interactive);
  useEffect(() => {
    interactiveRef.current = interactive;
  }, [interactive]);

  useEffect(() => {
    // 1. Guard against non-browser or unmounted DOM
    if (typeof window === "undefined") return;
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;

    // 2. Offscreen check — do NOT call getContext on canvasRef.current!
    if (!probeWebGLSupport()) {
      setIsSupported(false);
      return;
    }

    // List of disposables to prevent GPU memory leaks
    const disposables: { dispose: () => void }[] = [];

    let animationFrameId: number;
    let handlePointerMove: (e: MouseEvent) => void;
    let ro: ResizeObserver | null = null;
    let io: IntersectionObserver | null = null;
    let renderer: THREE.WebGLRenderer | null = null;
    let timer: THREE.Timer | null = null;

    try {
      // Check prefers-reduced-motion safely
      let prefersReducedMotion = false;
      try {
        prefersReducedMotion = window.matchMedia?.(
          "(prefers-reduced-motion: reduce)"
        )?.matches ?? false;
      } catch {
        prefersReducedMotion = false;
      }

      // Container Dimensions
      let width = container.clientWidth || 400;
      let height = container.clientHeight || 450;

      // Scene & Camera
      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 100);
      camera.position.set(0, 0.6, 5.2);
      camera.lookAt(0, 0.35, 0);

      // WebGL Renderer (Wrapped in try/catch)
      renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(width, height, false);
      if (THREE.NeutralToneMapping !== undefined) {
        renderer.toneMapping = THREE.NeutralToneMapping;
      }
      renderer.toneMappingExposure = 1.15;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;

      // Materials
      const brassMaterial = new THREE.MeshStandardMaterial({
        color: 0xdeb852,
        metalness: 0.88,
        roughness: 0.28,
        envMapIntensity: 1.2,
      });
      disposables.push(brassMaterial);

      const plinthMaterial = new THREE.MeshStandardMaterial({
        color: 0x141a24,
        metalness: 0.2,
        roughness: 0.7,
      });
      disposables.push(plinthMaterial);

      const goldLeafMaterial = new THREE.MeshStandardMaterial({
        color: 0xf5d061,
        metalness: 0.95,
        roughness: 0.18,
      });
      disposables.push(goldLeafMaterial);

      const chainMaterial = new THREE.MeshStandardMaterial({
        color: 0xc8a245,
        metalness: 0.8,
        roughness: 0.4,
      });
      disposables.push(chainMaterial);

      // Root Assembly
      const rootGroup = new THREE.Group();
      scene.add(rootGroup);

      // 1. Plinth (Base pedestal)
      const baseGeometry = new THREE.CylinderGeometry(0.85, 0.95, 0.14, 48);
      disposables.push(baseGeometry);
      const baseMesh = new THREE.Mesh(baseGeometry, plinthMaterial);
      baseMesh.position.y = -1.25;
      baseMesh.receiveShadow = true;
      rootGroup.add(baseMesh);

      const baseTrimGeom = new THREE.TorusGeometry(0.85, 0.03, 16, 48);
      baseTrimGeom.rotateX(Math.PI / 2);
      disposables.push(baseTrimGeom);
      const baseTrim = new THREE.Mesh(baseTrimGeom, goldLeafMaterial);
      baseTrim.position.y = -1.18;
      rootGroup.add(baseTrim);

      // 2. Central Fluted Pillar
      const pillarGeom = new THREE.CylinderGeometry(0.09, 0.14, 2.3, 32);
      disposables.push(pillarGeom);
      const pillarMesh = new THREE.Mesh(pillarGeom, brassMaterial);
      pillarMesh.position.y = -0.1;
      pillarMesh.castShadow = true;
      rootGroup.add(pillarMesh);

      const ringGeom = new THREE.TorusGeometry(0.15, 0.035, 16, 32);
      ringGeom.rotateX(Math.PI / 2);
      disposables.push(ringGeom);
      const lowerRing = new THREE.Mesh(ringGeom, goldLeafMaterial);
      lowerRing.position.y = -0.9;
      rootGroup.add(lowerRing);

      const upperRing = new THREE.Mesh(ringGeom, goldLeafMaterial);
      upperRing.position.y = 0.8;
      rootGroup.add(upperRing);

      // 3. Fulcrum Pivot & Finial
      const finialGeom = new THREE.SphereGeometry(0.12, 24, 24);
      disposables.push(finialGeom);
      const finial = new THREE.Mesh(finialGeom, goldLeafMaterial);
      finial.position.y = 1.1;
      rootGroup.add(finial);

      const topSpireGeom = new THREE.ConeGeometry(0.06, 0.25, 24);
      disposables.push(topSpireGeom);
      const topSpire = new THREE.Mesh(topSpireGeom, goldLeafMaterial);
      topSpire.position.y = 1.28;
      rootGroup.add(topSpire);

      // 4. Moving Crossbeam Group
      const beamGroup = new THREE.Group();
      beamGroup.position.set(0, 1.05, 0);
      rootGroup.add(beamGroup);

      const beamLength = 2.4;
      const beamGeom = new THREE.CylinderGeometry(0.035, 0.045, beamLength, 24);
      beamGeom.rotateZ(Math.PI / 2);
      disposables.push(beamGeom);
      const beamMesh = new THREE.Mesh(beamGeom, brassMaterial);
      beamMesh.castShadow = true;
      beamGroup.add(beamMesh);

      const bossGeom = new THREE.CylinderGeometry(0.09, 0.09, 0.12, 24);
      bossGeom.rotateX(Math.PI / 2);
      disposables.push(bossGeom);
      const boss = new THREE.Mesh(bossGeom, goldLeafMaterial);
      beamGroup.add(boss);

      // 5. Scale Pans
      const halfSpan = beamLength / 2 - 0.08;
      const leftAssembly = new THREE.Group();
      leftAssembly.position.set(-halfSpan, 0, 0);
      beamGroup.add(leftAssembly);

      const rightAssembly = new THREE.Group();
      rightAssembly.position.set(halfSpan, 0, 0);
      beamGroup.add(rightAssembly);

      const createSuspendedPan = () => {
        const panGroup = new THREE.Group();

        const panGeom = new THREE.SphereGeometry(
          0.52,
          32,
          16,
          0,
          Math.PI * 2,
          Math.PI * 0.55,
          Math.PI * 0.35
        );
        disposables.push(panGeom);
        const panMesh = new THREE.Mesh(panGeom, brassMaterial);
        panMesh.position.y = -0.95;
        panMesh.castShadow = true;
        panMesh.receiveShadow = true;
        panGroup.add(panMesh);

        const panRimGeom = new THREE.TorusGeometry(0.48, 0.018, 16, 48);
        panRimGeom.rotateX(Math.PI / 2);
        disposables.push(panRimGeom);
        const panRim = new THREE.Mesh(panRimGeom, goldLeafMaterial);
        panRim.position.y = -0.82;
        panGroup.add(panRim);

        const chainCount = 3;
        const chainRadius = 0.44;
        const chainHeight = 0.8;

        for (let i = 0; i < chainCount; i++) {
          const angle = (i * 2 * Math.PI) / chainCount;
          const x = Math.cos(angle) * chainRadius;
          const z = Math.sin(angle) * chainRadius;

          const start = new THREE.Vector3(0, 0, 0);
          const end = new THREE.Vector3(x, -chainHeight, z);
          const length = start.distanceTo(end);

          const linkGeom = new THREE.CylinderGeometry(0.009, 0.009, length, 8);
          disposables.push(linkGeom);
          const linkMesh = new THREE.Mesh(linkGeom, chainMaterial);

          const mid = new THREE.Vector3().addVectors(start, end).multiplyScalar(0.5);
          linkMesh.position.copy(mid);

          const dir = new THREE.Vector3().subVectors(end, start).normalize();
          linkMesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);

          panGroup.add(linkMesh);
        }

        const loopGeom = new THREE.TorusGeometry(0.035, 0.009, 12, 24);
        disposables.push(loopGeom);
        const loopMesh = new THREE.Mesh(loopGeom, goldLeafMaterial);
        panGroup.add(loopMesh);

        return panGroup;
      }

      const leftPan = createSuspendedPan();
      leftAssembly.add(leftPan);

      const rightPan = createSuspendedPan();
      rightAssembly.add(rightPan);

      // 6. Lighting
      const keyLight = new THREE.DirectionalLight(0xfff5dd, 2.8);
      keyLight.position.set(3, 4, 3.5);
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.width = 1024;
      keyLight.shadow.mapSize.height = 1024;
      keyLight.shadow.bias = -0.0005;
      scene.add(keyLight);

      const fillLight = new THREE.DirectionalLight(0xbad7f5, 1.2);
      fillLight.position.set(-3.5, 1.5, 2);
      scene.add(fillLight);

      const rimLight = new THREE.DirectionalLight(0xffdf88, 2.0);
      rimLight.position.set(0, 3, -4);
      scene.add(rimLight);

      const ambientLight = new THREE.AmbientLight(0xffffff, 0.7);
      scene.add(ambientLight);

      // Pointer Tracking
      let mouseX = 0;
      let mouseY = 0;
      let currentBeamAngle = 0;
      let beamVelocity = 0;

      handlePointerMove = (e: MouseEvent) => {
        if (!interactiveRef.current || prefersReducedMotion) return;
        const rect = container.getBoundingClientRect();
        if (rect.width <= 0 || rect.height <= 0) return;
        const x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        const y = -(((e.clientY - rect.top) / rect.height) * 2 - 1);
        mouseX = x;
        mouseY = y;
      };

      window.addEventListener("mousemove", handlePointerMove, { passive: true });

      // Resize Observer
      if (typeof ResizeObserver !== "undefined") {
        ro = new ResizeObserver(([entry]) => {
          if (!entry || !renderer) return;
          const { width: w, height: h } = entry.contentRect;
          if (w === 0 || h === 0) return;
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          renderer.setSize(w, h, false);
        });
        ro.observe(container);
      }

      // Visibility Gating
      let isVisible = true;
      if (typeof IntersectionObserver !== "undefined") {
        io = new IntersectionObserver(([entry]) => {
          isVisible = entry?.isIntersecting ?? true;
        });
        io.observe(container);
      }

      // Animation Loop with Spring Physics
      timer = new THREE.Timer();
      timer.connect(document);
      const animationTimer = timer;

      const animate = () => {
        animationFrameId = requestAnimationFrame(animate);
        animationTimer.update();
        if (!isVisible || !renderer) return;

        const dt = Math.min(animationTimer.getDelta(), 0.1);
        const elapsed = animationTimer.getElapsed();

        if (!prefersReducedMotion) {
          const ambientBreath = Math.sin(elapsed * 0.9) * 0.035;
          const mouseTilt = mouseX * 0.12;
          const totalTarget = tiltRef.current + mouseTilt + ambientBreath;

          const stiffness = 14;
          const damping = 3.8;
          const displacement = currentBeamAngle - totalTarget;
          const springForce = -stiffness * displacement;
          const dampingForce = -damping * beamVelocity;
          const acceleration = springForce + dampingForce;

          beamVelocity += acceleration * dt;
          currentBeamAngle += beamVelocity * dt;

          beamGroup.rotation.z = currentBeamAngle;
          leftPan.rotation.z = -currentBeamAngle;
          rightPan.rotation.z = -currentBeamAngle;

          rootGroup.rotation.y = THREE.MathUtils.lerp(
            rootGroup.rotation.y,
            mouseX * 0.18,
            0.04
          );
          rootGroup.rotation.x = THREE.MathUtils.lerp(
            rootGroup.rotation.x,
            -mouseY * 0.08,
            0.04
          );
        } else {
          beamGroup.rotation.z = 0;
          leftPan.rotation.z = 0;
          rightPan.rotation.z = 0;
          rootGroup.rotation.set(0, 0, 0);
        }

        renderer.render(scene, camera);
      };

      animate();
      setIsLoaded(true);
      setIsSupported(true);
    } catch (err) {
      console.warn("[Themis 3D Scales]: WebGL initialization bypassed gracefully:", err);
      setIsSupported(false);
    }

    // Cleanup & WebGL Resource Disposal
    return () => {
      if (animationFrameId) {
        cancelAnimationFrame(animationFrameId);
      }
      if (handlePointerMove) {
        window.removeEventListener("mousemove", handlePointerMove);
      }
      if (ro) {
        ro.disconnect();
      }
      if (io) {
        io.disconnect();
      }
      timer?.dispose();

      // Dispose all GPU geometries & materials
      disposables.forEach((item) => {
        try {
          item.dispose();
        } catch {
          // ignore
        }
      });

      // Dispose renderer
      if (renderer) {
        try {
          renderer.dispose();
        } catch {
          // ignore
        }
      }
    };
  }, []); // Run effect only ONCE on mount

  return (
    <div
      ref={containerRef}
      className={`relative w-full h-full min-h-[360px] md:min-h-[440px] flex items-center justify-center select-none ${className}`}
      aria-label="3D Adolat Mezoni — Qonun va adolatning ramziy tarozisi"
      role="img"
    >
      {isSupported ? (
        <canvas
          ref={canvasRef}
          className="w-full h-full block touch-pan-y"
          style={{ pointerEvents: interactive ? "auto" : "none" }}
        />
      ) : (
        /* Graceful, tactile 2D Judicial Seal Fallback */
        <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center bg-stone-900/10 backdrop-blur-sm rounded-xl border border-amber-900/20">
          <div className="w-20 h-20 rounded-full bg-[#0B132B] border-2 border-[#C59B27] flex items-center justify-center text-[#C59B27] mb-3 shadow-lg">
            <svg
              className="w-12 h-12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
            >
              <path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" />
              <path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z" />
              <path d="M7 21h10" />
              <path d="M12 3v18" />
              <path d="M3 7h18" />
            </svg>
          </div>
          <span className="font-editorial-heading text-xl font-bold text-slate-100">
            Adolat Mezoni
          </span>
          <span className="text-xs text-amber-200/90 max-w-xs mt-1.5 leading-relaxed font-serif">
            &ldquo;Kuch adolatdadir&rdquo; — O&apos;zbekiston Respublikasi
            Konstitutsiyasi va qonun ustuvorligi kafolati
          </span>
        </div>
      )}

      {/* Subtle tactile plinth label */}
      <div className="absolute bottom-2 left-1/2 -translate-x-1/2 pointer-events-none px-3.5 py-1 rounded-full bg-amber-950/40 backdrop-blur-md border border-amber-500/25 text-[10px] tracking-widest uppercase font-mono text-amber-200 shadow-sm opacity-90">
        Adolat Mezoni • 3D Interaktiv Muvozanat
      </div>
    </div>
  );
}
