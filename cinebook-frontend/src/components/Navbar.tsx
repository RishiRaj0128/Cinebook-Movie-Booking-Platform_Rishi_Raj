import React from 'react';
import { Film, User, LogOut, Ticket, MapPin, PlusCircle, Repeat, Flashlight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import SiriOrb from '@/components/smoothui/siri-orb';
import { ShimmerButton } from '@/components/ui/shimmer-button';
import { Shine } from '@/components/animate-ui/primitives/effects/shine';

interface NavbarProps {
  selectedCity: string;
  cities: string[];
  onSelectCity: (city: string) => void;
  onOpenAuth: () => void;
  onOpenBookings: () => void;
  onOpenAdmin: () => void;
  onOpenFairExchange: () => void;
  onOpenAiChat?: () => void;
  flashlightMode?: boolean;
  onToggleFlashlight?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  selectedCity,
  cities,
  onSelectCity,
  onOpenAuth,
  onOpenBookings,
  onOpenAdmin,
  onOpenFairExchange,
  onOpenAiChat,
  flashlightMode = false,
  onToggleFlashlight,
}) => {
  const { user, logout, isAdmin } = useAuth();

  return (
    <header className="navbar liquid-glass shadow-[0_12px_40px_rgba(0,0,0,0.45)]">
      <div className="flex flex-wrap items-center gap-4">
        <Shine enableOnHover loop className="rounded-xl">
          <a href="/" className="brand-logo px-1">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#e50914] to-[#99050c] shadow-[0_0_20px_rgba(229,9,20,0.55)]">
              <Film color="#ffffff" size={20} />
            </div>
            <span className="text-white">
              Cine<span className="text-[#e50914]">Book</span>
            </span>
            <span className="ml-1 rounded-full border border-white/15 bg-white/5 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-sky-300">
              3D
            </span>
          </a>
        </Shine>

        {/* Global City Selector */}
        <div className="flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 backdrop-blur-md transition hover:border-white/25">
          <MapPin size={15} color="#e50914" />
          <select
            value={selectedCity}
            onChange={(e) => onSelectCity(e.target.value)}
            aria-label="Select City"
            className="cursor-pointer border-none bg-transparent text-sm font-semibold text-slate-100 outline-none"
          >
            <option value="All" className="bg-[#0f172a] text-white">
              All Cities
            </option>
            {Array.from(
              new Set([
                ...cities,
                'Ahmedabad',
                'Bengaluru',
                'Bhubaneswar',
                'Chandigarh',
                'Chennai',
                'Delhi',
                'Guwahati',
                'Hyderabad',
                'Indore',
                'Jaipur',
                'Kochi',
                'Kolkata',
                'Lucknow',
                'Mumbai',
                'Patna',
                'Pune',
                'Surat',
                'Visakhapatnam',
              ])
            )
              .sort()
              .map((city) => (
                <option key={city} value={city} className="bg-[#0f172a] text-white">
                  {city}
                </option>
              ))}
          </select>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        {onOpenAiChat && (
          <button
            type="button"
            onClick={onOpenAiChat}
            className="group relative flex items-center gap-2 rounded-full border border-red-500/40 bg-red-500/10 px-3.5 py-1.5 text-sm font-semibold text-red-200 transition hover:border-red-400 hover:bg-red-500/20"
          >
            <SiriOrb
              size="20px"
              colors={{ c1: '#e50914', c2: '#f59e0b', c3: '#38bdf8', c4: '#ec4899' }}
            />
            <span>AI Concierge</span>
            <span className="rounded-full bg-[#e50914] px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
              Agent
            </span>
          </button>
        )}

        <Shine enableOnHover className="rounded-full">
          <button
            type="button"
            onClick={onOpenFairExchange}
            className="flex items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-1.5 text-sm font-semibold text-emerald-300 transition hover:border-emerald-400 hover:bg-emerald-500/20"
          >
            <Repeat size={14} />
            <span>Fair Exchange</span>
            <span className="rounded-full bg-emerald-400 px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-emerald-950">
              Live
            </span>
          </button>
        </Shine>

        {onToggleFlashlight && (
          <button
            type="button"
            onClick={onToggleFlashlight}
            aria-pressed={flashlightMode}
            title="Toggle Theatre Usher Flashlight Mode"
            className={`flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-bold transition ${
              flashlightMode
                ? 'border-amber-400/70 bg-amber-400/20 text-amber-200 shadow-[0_0_16px_rgba(245,158,11,0.35)]'
                : 'border-white/15 bg-white/5 text-slate-300 hover:border-white/30 hover:text-white'
            }`}
          >
            <Flashlight size={14} />
            <span>{flashlightMode ? 'Torch On' : 'Torch'}</span>
          </button>
        )}

        {isAdmin && (
          <button
            type="button"
            className="btn btn-secondary rounded-full py-1.5 text-sm"
            onClick={onOpenAdmin}
          >
            <PlusCircle size={15} /> Admin Panel
          </button>
        )}

        {user ? (
          <>
            <button
              type="button"
              className="btn btn-secondary rounded-full py-1.5 text-sm"
              onClick={onOpenBookings}
            >
              <Ticket size={15} /> My Tickets
            </button>
            <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1.5">
              <User size={15} color="#e50914" />
              <span className="text-sm font-semibold text-slate-100">
                {user.fullName || user.email}
              </span>
            </div>
            <button
              type="button"
              className="btn btn-secondary rounded-full p-2"
              onClick={logout}
              title="Logout"
              aria-label="Logout"
            >
              <LogOut size={15} />
            </button>
          </>
        ) : (
          <ShimmerButton
            onClick={onOpenAuth}
            shimmerColor="#fca5a5"
            background="linear-gradient(135deg, #e50914, #b90710)"
            borderRadius="9999px"
            className="px-5 py-2 text-sm font-bold shadow-[0_6px_22px_rgba(229,9,20,0.45)]"
          >
            Sign In
          </ShimmerButton>
        )}
      </div>
    </header>
  );
};
