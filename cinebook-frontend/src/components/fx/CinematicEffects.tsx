import React, { useCallback, useEffect, useRef, useState } from 'react';

/**
 * 1. Sunset Scroll: updates --sunset-progress (0..1) on <html> via rAF with zero React re-renders.
 */
export const SunsetScrollBackdrop: React.FC = () => {
  useEffect(() => {
    let rafId = 0;
    const update = () => {
      rafId = 0;
      const doc = document.documentElement;
      const maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      const progress = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      doc.style.setProperty('--sunset-progress', progress.toFixed(3));
    };
    const onScroll = () => {
      if (!rafId) {
        rafId = window.requestAnimationFrame(update);
      }
    };
    update();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, []);

  return <div aria-hidden="true" className="fx-sunset-scroll" />;
};

/**
 * 2. Flashlight Mode: smooth cursor spotlight using direct CSS variables (zero re-renders).
 */
export const FlashlightOverlay: React.FC<{ active: boolean }> = ({ active }) => {
  const layerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!active) return;
    let rafId = 0;
    let nextX = '50vw';
    let nextY = '40vh';

    const applyPos = () => {
      rafId = 0;
      if (layerRef.current) {
        layerRef.current.style.setProperty('--torch-x', nextX);
        layerRef.current.style.setProperty('--torch-y', nextY);
      }
    };

    const handleMove = (e: PointerEvent) => {
      nextX = `${e.clientX}px`;
      nextY = `${e.clientY}px`;
      if (!rafId) {
        rafId = window.requestAnimationFrame(applyPos);
      }
    };

    window.addEventListener('pointermove', handleMove, { passive: true });
    return () => {
      window.removeEventListener('pointermove', handleMove);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [active]);

  if (!active) return null;
  return <div ref={layerRef} aria-hidden="true" className="fx-flashlight-overlay" />;
};

const EMBER_OFFSETS = [
  { left: '8%', top: '18%', delay: '0s', color: '#f59e0b' },
  { left: '24%', top: '78%', delay: '0.2s', color: '#e50914' },
  { left: '46%', top: '12%', delay: '0.35s', color: '#38bdf8' },
  { left: '68%', top: '82%', delay: '0.15s', color: '#f59e0b' },
  { left: '84%', top: '24%', delay: '0.45s', color: '#e50914' },
  { left: '94%', top: '66%', delay: '0.25s', color: '#fde68a' },
];

/**
 * 3. Particle Text: cinema title typography with glowing ember particles on hover/focus.
 */
export const ParticleText: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => {
  return (
    <span className={`fx-particle-text group relative inline-block ${className}`}>
      <span className="relative z-10">{children}</span>
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-visible">
        {EMBER_OFFSETS.map((ember, idx) => (
          <span
            key={idx}
            className="fx-particle-dot"
            style={{
              left: ember.left,
              top: ember.top,
              animationDelay: ember.delay,
              backgroundColor: ember.color,
              boxShadow: `0 0 10px ${ember.color}`,
            }}
          />
        ))}
      </span>
    </span>
  );
};

/**
 * 4. Ink Reveal: organic radial ink-wash mask reveal for AI responses and story copy.
 */
export const InkReveal: React.FC<{
  children: React.ReactNode;
  revealKey?: string | number;
  className?: string;
}> = ({ children, revealKey, className = '' }) => {
  return (
    <div key={revealKey} className={`fx-ink-reveal ${className}`}>
      {children}
    </div>
  );
};

export interface RipplePoint {
  id: number;
  x: number;
  y: number;
}

/**
 * 5. Pond Ripple: concentric water-surface ripples anchored to click coordinates.
 */
export function usePondRipple() {
  const [ripples, setRipples] = useState<RipplePoint[]>([]);
  const nextIdRef = useRef(1);

  const triggerRipple = useCallback((e: React.MouseEvent<HTMLElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const id = nextIdRef.current++;
    setRipples((prev) => [...prev.slice(-3), { id, x, y }]);
    window.setTimeout(() => {
      setRipples((prev) => prev.filter((r) => r.id !== id));
    }, 680);
  }, []);

  return { ripples, triggerRipple };
}

export const PondRippleLayer: React.FC<{ ripples: RipplePoint[] }> = ({ ripples }) => {
  if (ripples.length === 0) return null;
  return (
    <span aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]">
      {ripples.map((r) => (
        <span
          key={r.id}
          className="fx-pond-ripple"
          style={{ left: `${r.x}px`, top: `${r.y}px` }}
        />
      ))}
    </span>
  );
};

const SHARDS = [
  { clip: 'polygon(0 0, 52% 18%, 22% 58%)', tx: '-38px', ty: '-42px', rot: '-26deg' },
  { clip: 'polygon(52% 18%, 100% 0, 74% 48%)', tx: '44px', ty: '-36px', rot: '28deg' },
  { clip: 'polygon(22% 58%, 74% 48%, 48% 100%)', tx: '8px', ty: '48px', rot: '16deg' },
  { clip: 'polygon(0 0, 22% 58%, 0 100%)', tx: '-46px', ty: '24px', rot: '-32deg' },
  { clip: 'polygon(74% 48%, 100% 0, 100% 100%)', tx: '48px', ty: '30px', rot: '24deg' },
  { clip: 'polygon(22% 58%, 48% 100%, 0 100%)', tx: '-26px', ty: '46px', rot: '-18deg' },
];

/**
 * 6. Glass Shatter: crystal fracture shards burst for sold-out/claim/cancel impacts.
 */
export const GlassShatterBurst: React.FC<{ active: boolean }> = ({ active }) => {
  if (!active) return null;
  return (
    <span aria-hidden="true" className="pointer-events-none absolute inset-0 z-30 overflow-hidden rounded-[inherit]">
      {SHARDS.map((shard, idx) => (
        <span
          key={idx}
          className="fx-glass-shard"
          style={
            {
              clipPath: shard.clip,
              '--shard-tx': shard.tx,
              '--shard-ty': shard.ty,
              '--shard-rot': shard.rot,
            } as React.CSSProperties
          }
        />
      ))}
    </span>
  );
};
