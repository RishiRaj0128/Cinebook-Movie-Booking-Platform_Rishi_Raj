import React, { useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { Sparkles, Stars } from '@react-three/drei';
import * as THREE from 'three';
import { WebGLSafeBoundary } from './WebGLSafeBoundary';

function AmbientDepthField() {
  const fieldRef = useRef<THREE.Group>(null);

  useFrame((_, delta) => {
    if (fieldRef.current) {
      fieldRef.current.rotation.y += delta * 0.03;
    }
  });

  return (
    <group ref={fieldRef}>
      <Stars
        radius={45}
        depth={25}
        count={240}
        factor={2.0}
        saturation={0.2}
        fade
        speed={0.4}
      />
      <Sparkles
        count={16}
        scale={[10, 4, 4]}
        size={1.8}
        speed={0.2}
        color="#f59e0b"
        opacity={0.65}
      />
    </group>
  );
}

interface CinemaStageCanvasProps {
  className?: string;
}

export const CinemaStageCanvas: React.FC<CinemaStageCanvasProps> = ({ className }) => {
  return (
    <WebGLSafeBoundary
      fallback={
        <div
          className={className}
          style={{
            background:
              'radial-gradient(circle at 80% 35%, rgba(229,9,20,0.16), transparent 60%)',
          }}
        />
      }
    >
      <div className={className} style={{ pointerEvents: 'none' }}>
        <Canvas
          dpr={1}
          camera={{ position: [0, 0, 6], fov: 45 }}
          gl={{ alpha: true, antialias: false, powerPreference: 'low-power' }}
        >
          <AmbientDepthField />
        </Canvas>
      </div>
    </WebGLSafeBoundary>
  );
};
