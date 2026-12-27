import React, { useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, RoundedBox, Text, Sparkles } from '@react-three/drei';
import * as THREE from 'three';
import { ShowSeat } from '../../types';
import { WebGLSafeBoundary } from './WebGLSafeBoundary';

interface Auditorium3DCanvasProps {
  seats: ShowSeat[];
  selectedSeatIds: string[];
  hoveredSeat: ShowSeat | null;
  movieTitle?: string;
  cameraMode: 'ORBIT' | 'POV';
  onHoverSeat: (seat: ShowSeat | null) => void;
  onToggleSeat: (seat: ShowSeat) => void;
}

const ROW_INDEX_MAP: Record<string, number> = {
  A: 0,
  B: 1,
  C: 2,
  D: 3,
  E: 4,
};

function getSeatPosition(rowLabel: string, seatNumber: number, totalCols: number): [number, number, number] {
  const rowIdx = ROW_INDEX_MAP[rowLabel.toUpperCase()] ?? Math.max(0, rowLabel.toUpperCase().charCodeAt(0) - 65);
  const centerOffset = (totalCols + 1) / 2;
  const x = (seatNumber - centerOffset) * 0.92;
  const y = rowIdx * 0.42;
  const z = -1.6 + rowIdx * 1.15;
  return [x, y, z];
}

function SeatMesh({
  seat,
  position,
  isSelected,
  isHovered,
  onHover,
  onToggle,
}: {
  seat: ShowSeat;
  position: [number, number, number];
  isSelected: boolean;
  isHovered: boolean;
  onHover: (s: ShowSeat | null) => void;
  onToggle: (s: ShowSeat) => void;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const isAvailable = seat.status === 'AVAILABLE';
  const isLocked = seat.status === 'LOCKED';
  const isBooked = seat.status === 'BOOKED';
  const seatType = seat.seat?.seatType || 'REGULAR';

  const baseColor = useMemo(() => {
    if (isSelected) return '#e50914';
    if (isLocked) return '#f59e0b';
    if (isBooked) return '#1e293b';
    if (seatType === 'RECLINER') return '#7c3aed';
    if (seatType === 'PREMIUM') return '#0284c7';
    return '#334155';
  }, [isSelected, isLocked, isBooked, seatType]);

  const emissiveColor = useMemo(() => {
    if (isSelected) return '#e50914';
    if (isHovered && isAvailable) return '#38bdf8';
    if (isLocked) return '#d97706';
    return '#000000';
  }, [isSelected, isHovered, isAvailable, isLocked]);

  useFrame((_, delta) => {
    if (!groupRef.current) return;
    const targetY = position[1] + (isSelected ? 0.14 : isHovered && isAvailable ? 0.08 : 0);
    const targetScale = isSelected ? 1.1 : isHovered && isAvailable ? 1.07 : 1;
    groupRef.current.position.y = THREE.MathUtils.lerp(groupRef.current.position.y, targetY, delta * 10);
    groupRef.current.scale.setScalar(THREE.MathUtils.lerp(groupRef.current.scale.x, targetScale, delta * 10));
  });

  return (
    <group
      ref={groupRef}
      position={position}
      onPointerOver={(e) => {
        e.stopPropagation();
        document.body.style.cursor = isAvailable ? 'pointer' : 'not-allowed';
        onHover(seat);
      }}
      onPointerOut={(e) => {
        e.stopPropagation();
        document.body.style.cursor = 'auto';
        onHover(null);
      }}
      onClick={(e) => {
        e.stopPropagation();
        if (isAvailable) onToggle(seat);
      }}
    >
      {/* Seat Cushion */}
      <RoundedBox args={[0.62, 0.16, 0.54]} radius={0.04} smoothness={2} position={[0, 0.12, 0]}>
        <meshStandardMaterial
          color={baseColor}
          emissive={emissiveColor}
          emissiveIntensity={isSelected ? 0.75 : isHovered ? 0.45 : 0.15}
          metalness={0.35}
          roughness={0.45}
          opacity={isBooked ? 0.42 : 1}
          transparent={isBooked}
        />
      </RoundedBox>

      {/* Seat Backrest */}
      <RoundedBox
        args={[0.6, seatType === 'RECLINER' ? 0.62 : 0.5, 0.15]}
        radius={0.04}
        smoothness={2}
        position={[0, 0.4, 0.24]}
        rotation={[seatType === 'RECLINER' ? 0.22 : 0.1, 0, 0]}
      >
        <meshStandardMaterial
          color={baseColor}
          emissive={emissiveColor}
          emissiveIntensity={isSelected ? 0.65 : isHovered ? 0.4 : 0.1}
          metalness={0.35}
          roughness={0.4}
          opacity={isBooked ? 0.42 : 1}
          transparent={isBooked}
        />
      </RoundedBox>

      {/* Left & Right Armrests */}
      <RoundedBox args={[0.08, 0.14, 0.46]} radius={0.02} smoothness={2} position={[-0.32, 0.22, 0.04]}>
        <meshStandardMaterial color="#0f172a" metalness={0.5} roughness={0.4} />
      </RoundedBox>
      <RoundedBox args={[0.08, 0.14, 0.46]} radius={0.02} smoothness={2} position={[0.32, 0.22, 0.04]}>
        <meshStandardMaterial color="#0f172a" metalness={0.5} roughness={0.4} />
      </RoundedBox>
    </group>
  );
}

function CameraController({
  cameraMode,
  focusSeat,
  totalCols,
}: {
  cameraMode: 'ORBIT' | 'POV';
  focusSeat: ShowSeat | null;
  totalCols: number;
}) {
  const { camera } = useThree();
  const targetLook = useRef(new THREE.Vector3(0, 0.8, -1.5));

  useFrame((_, delta) => {
    if (cameraMode === 'POV' && focusSeat) {
      const [sx, sy, sz] = getSeatPosition(
        focusSeat.seat?.rowLabel || 'C',
        focusSeat.seat?.seatNumber || 4,
        totalCols
      );
      const desiredPos = new THREE.Vector3(sx, sy + 0.78, sz - 0.05);
      const screenTarget = new THREE.Vector3(0, 1.85, -5.6);
      camera.position.lerp(desiredPos, delta * 4.5);
      targetLook.current.lerp(screenTarget, delta * 4.5);
      camera.lookAt(targetLook.current);
    }
  });

  return cameraMode === 'ORBIT' ? (
    <OrbitControls
      enablePan={false}
      minDistance={5}
      maxDistance={15}
      minPolarAngle={0.35}
      maxPolarAngle={Math.PI / 2.15}
      target={[0, 0.6, 0]}
    />
  ) : null;
}

export const Auditorium3DCanvas: React.FC<Auditorium3DCanvasProps> = ({
  seats,
  selectedSeatIds,
  hoveredSeat,
  movieTitle,
  cameraMode,
  onHoverSeat,
  onToggleSeat,
}) => {
  const totalCols = useMemo(() => {
    return Math.max(8, ...seats.map((s) => s.seat?.seatNumber || 1));
  }, [seats]);

  const focusSeat = useMemo(() => {
    if (hoveredSeat) return hoveredSeat;
    if (selectedSeatIds.length > 0) {
      return seats.find((s) => s.id === selectedSeatIds[selectedSeatIds.length - 1]) || null;
    }
    return seats.find((s) => s.seat?.rowLabel === 'C' && s.seat?.seatNumber === 4) || seats[0] || null;
  }, [hoveredSeat, selectedSeatIds, seats]);

  return (
    <WebGLSafeBoundary
      fallback={
        <div className="flex h-[320px] items-center justify-center rounded-2xl border border-white/10 bg-slate-950/80 text-sm text-slate-400">
          3D Hall preview unavailable on this device — use Classic Grid View below.
        </div>
      }
    >
      <div className="relative h-[340px] w-full overflow-hidden rounded-2xl border border-white/15 bg-gradient-to-b from-[#070912] to-[#020307] shadow-2xl">
        <Canvas dpr={[1, 1.5]} camera={{ position: [0, 5.8, 8.8], fov: 46 }}>
          <color attach="background" args={['#05070e']} />
          <fog attach="fog" args={['#05070e', 10, 26]} />

          <ambientLight intensity={0.45} />
          <pointLight position={[0, 4.5, -3.5]} intensity={2.4} color="#e50914" />
          <pointLight position={[0, 6, 4]} intensity={1.3} color="#38bdf8" />
          <directionalLight position={[5, 8, 5]} intensity={0.7} color="#ffffff" />

          <Sparkles count={35} scale={[11, 5, 11]} size={1.8} speed={0.2} color="#38bdf8" />

          {/* Curved IMAX Screen */}
          <group position={[0, 1.9, -5.6]}>
            <RoundedBox args={[7.4, 3.2, 0.16]} radius={0.08} smoothness={4}>
              <meshStandardMaterial
                color="#f8fafc"
                emissive="#e2e8f0"
                emissiveIntensity={0.42}
                roughness={0.25}
              />
            </RoundedBox>
            <RoundedBox args={[7.6, 3.4, 0.1]} radius={0.1} smoothness={4} position={[0, 0, -0.06]}>
              <meshStandardMaterial color="#e50914" emissive="#e50914" emissiveIntensity={0.85} />
            </RoundedBox>
            <Text position={[0, 0.35, 0.1]} fontSize={0.22} color="#64748b" anchorX="center">
              IMAX DOLBY ATMOS SCREEN
            </Text>
            <Text
              position={[0, -0.1, 0.1]}
              fontSize={0.34}
              maxWidth={6.5}
              color="#0f172a"
              anchorX="center"
            >
              {movieTitle || 'NOW SHOWING'}
            </Text>
          </group>

          {/* Theater Floor & Stepped Tier Risers */}
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.1, 0.5]}>
            <planeGeometry args={[14, 15]} />
            <meshStandardMaterial color="#090d16" roughness={0.85} metalness={0.2} />
          </mesh>
          {[0, 1, 2, 3, 4].map((rIdx) => (
            <mesh key={rIdx} position={[0, rIdx * 0.42 - 0.15, -1.6 + rIdx * 1.15]}>
              <boxGeometry args={[totalCols * 0.96, 0.24, 1.08]} />
              <meshStandardMaterial color="#0f172a" roughness={0.8} metalness={0.2} />
            </mesh>
          ))}

          {/* Glowing Red Aisle Light Strips */}
          <mesh position={[-totalCols * 0.5 - 0.25, 0.95, 0.7]} rotation={[-0.35, 0, 0]}>
            <boxGeometry args={[0.06, 0.04, 6.2]} />
            <meshStandardMaterial color="#e50914" emissive="#e50914" emissiveIntensity={1.2} />
          </mesh>
          <mesh position={[totalCols * 0.5 + 0.25, 0.95, 0.7]} rotation={[-0.35, 0, 0]}>
            <boxGeometry args={[0.06, 0.04, 6.2]} />
            <meshStandardMaterial color="#e50914" emissive="#e50914" emissiveIntensity={1.2} />
          </mesh>

          {/* Interactive 3D Seats */}
          {seats.map((seat) => {
            const row = seat.seat?.rowLabel || 'A';
            const num = seat.seat?.seatNumber || 1;
            const pos = getSeatPosition(row, num, totalCols);
            return (
              <SeatMesh
                key={seat.id}
                seat={seat}
                position={pos}
                isSelected={selectedSeatIds.includes(seat.id)}
                isHovered={hoveredSeat?.id === seat.id}
                onHover={onHoverSeat}
                onToggle={onToggleSeat}
              />
            );
          })}

          <CameraController cameraMode={cameraMode} focusSeat={focusSeat} totalCols={totalCols} />
        </Canvas>

        {/* Floating HUD Controls Instruction */}
        <div className="pointer-events-none absolute bottom-2.5 left-3 right-3 flex items-center justify-between text-[11px] text-slate-300">
          <span className="rounded-full border border-white/10 bg-black/65 px-2.5 py-1 backdrop-blur-md">
            {cameraMode === 'ORBIT'
              ? 'Drag to rotate 360° • Scroll to zoom • Click any seat'
              : `First-Person POV: Seat ${focusSeat?.seat?.rowLabel || 'C'}${focusSeat?.seat?.seatNumber || '4'}`}
          </span>
          {hoveredSeat && (
            <span className="rounded-full border border-sky-400/40 bg-sky-950/80 px-2.5 py-1 font-semibold text-sky-200 backdrop-blur-md">
              {hoveredSeat.seat.rowLabel}
              {hoveredSeat.seat.seatNumber} • {hoveredSeat.seat.seatType} • ₹{(hoveredSeat.price / 100).toFixed(0)}
            </span>
          )}
        </div>
      </div>
    </WebGLSafeBoundary>
  );
};
