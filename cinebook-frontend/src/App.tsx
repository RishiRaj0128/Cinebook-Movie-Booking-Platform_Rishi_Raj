import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { MovieCard } from './components/MovieCard';
import { AuthModal } from './components/AuthModal';
import { SeatMapModal } from './components/SeatMapModal';
import { ShowtimeModal } from './components/ShowtimeModal';
import { MyBookingsModal } from './components/MyBookingsModal';
import { AdminDashboardModal } from './components/AdminDashboardModal';
import { TicketModal } from './components/TicketModal';
import { TrailerModal } from './components/TrailerModal';
import { AiSearchBox } from './components/AiSearchBox';
import { FairExchangeModal } from './components/booking/FairExchangeModal';
import { GroupBookingModal } from './components/booking/GroupBookingModal';
import { AIChatDrawer } from './components/ai/AIChatDrawer';
import { CinemaStageCanvas } from './components/three/CinemaStageCanvas';
import { Movie, Show, Booking, ResaleListing, GroupBookingSession } from './types';
import { api, BackendStatus } from './services/api';
import {
  Film,
  Filter,
  Play,
  CheckCircle,
  Sparkles,
  ChevronLeft,
  ChevronRight,
  Search,
  Loader2,
} from 'lucide-react';
import { SparklesText } from '@/components/ui/sparkles-text';
import { ShimmerButton } from '@/components/ui/shimmer-button';
import { NumberTicker } from '@/components/ui/number-ticker';
import { BorderBeam } from '@/components/ui/border-beam';
import { Shine } from '@/components/animate-ui/primitives/effects/shine';
import SiriOrb from '@/components/smoothui/siri-orb';
import {
  SunsetScrollBackdrop,
  FlashlightOverlay,
  ParticleText,
  InkReveal,
} from './components/fx/CinematicEffects';

export function App() {
  const [movies, setMovies] = useState<Movie[]>([]);
  const [genres, setGenres] = useState<string[]>([]);
  const [selectedGenre, setSelectedGenre] = useState<string>('');
  const [selectedLanguage, setSelectedLanguage] = useState<string>('');
  const [cities, setCities] = useState<string[]>([]);
  const [selectedCity, setSelectedCity] = useState<string>('All');

  const [featuredMovie, setFeaturedMovie] = useState<Movie | null>(null);
  const [featuredIndex, setFeaturedIndex] = useState<number>(0);
  const [showtimeMovie, setShowtimeMovie] = useState<Movie | null>(null);
  const [selectedShow, setSelectedShow] = useState<Show | null>(null);
  const [confirmedBooking, setConfirmedBooking] = useState<Booking | null>(null);
  const [trailerMovie, setTrailerMovie] = useState<Movie | null>(null);
  const [loading, setLoading] = useState(true);

  // Interactive Feature States
  const [showFairExchangeModal, setShowFairExchangeModal] = useState<boolean>(false);
  const [userResaleListings, setUserResaleListings] = useState<ResaleListing[]>(() => {
    try {
      return JSON.parse(localStorage.getItem('cinebook_resale_listings') || '[]');
    } catch {
      return [];
    }
  });
  const [activeGroupSession, setActiveGroupSession] = useState<GroupBookingSession | null>(null);
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [visibleCount, setVisibleCount] = useState<number>(20);

  const displayedMovies = movies.filter((m) => {
    const matchesLang =
      !selectedLanguage ||
      (m.language && m.language.toLowerCase() === selectedLanguage.toLowerCase());
    const q = searchTerm.trim().toLowerCase();
    const matchesSearch =
      !q ||
      m.title.toLowerCase().includes(q) ||
      (m.genre && m.genre.toLowerCase().includes(q));
    return matchesLang && matchesSearch;
  });

  const visibleMovies = displayedMovies.slice(0, visibleCount);

  // Modals
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [showBookingsModal, setShowBookingsModal] = useState(false);
  const [showAdminModal, setShowAdminModal] = useState(false);
  const [showSuccessBanner, setShowSuccessBanner] = useState(false);
  const [showAiChatDrawer, setShowAiChatDrawer] = useState(false);
  const [backendStatus, setBackendStatus] = useState<BackendStatus>('idle');
  const [flashlightMode, setFlashlightMode] = useState(false);

  useEffect(() => {
    const unsubscribe = api.onBackendStatusChange(setBackendStatus);
    return () => {
      unsubscribe();
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const loadCatalog = async () => {
      await fetchMovies();
      if (!cancelled && api.wasLastCatalogFallback()) {
        const liveMovies = await api.hydrateLiveMovies(selectedGenre || undefined);
        if (!cancelled && liveMovies && liveMovies.length > 0) {
          setMovies(liveMovies);
          const heroPick = liveMovies.find((m) => Boolean(m.trailerUrl)) || liveMovies[0];
          setFeaturedMovie(heroPick);
          setFeaturedIndex(Math.max(0, liveMovies.indexOf(heroPick)));
          fetchGenres();
          fetchCities();
        }
      }
    };
    loadCatalog();
    fetchGenres();
    fetchCities();
    checkTicketUrlQuery();
    return () => {
      cancelled = true;
    };
  }, [selectedGenre]);

  const checkTicketUrlQuery = async () => {
    const params = new URLSearchParams(window.location.search);
    const ticketId = params.get('ticketId');
    if (ticketId) {
      try {
        const b = await api.getPublicBooking(ticketId);
        setConfirmedBooking(b);
      } catch (err) {
        console.error('Failed to load scanned ticket pass:', err);
      }
    }

    const groupId = params.get('groupId');
    if (groupId) {
      const stored = localStorage.getItem(`cinebook_group_${groupId}`);
      if (stored) {
        try {
          setActiveGroupSession(JSON.parse(stored));
        } catch {}
      } else {
        const demoSession: GroupBookingSession = {
          groupId,
          show: {
            id: 'grp-show-1',
            movie: {
              id: 'm-grp',
              title: 'Roshagni',
              description: 'Action blockbuster screening',
              durationMinutes: 140,
              genre: 'Action, Thriller',
              language: 'Kannada',
              posterUrl: 'https://images.unsplash.com/photo-1536440136628-849c177e76a1?w=400&q=80',
              releaseDate: '2026-01-01',
              isActive: true,
            },
            screen: {
              id: 'scr-grp',
              name: 'IMAX Screen 1',
              totalRows: 5,
              totalColumns: 8,
              theater: {
                id: 'th-grp',
                name: "PVR IMAX Director's Cut",
                city: 'Mumbai',
                address: 'Central Mall, Downtown',
              },
            },
            startTime: new Date().toISOString(),
            endTime: new Date(Date.now() + 2.5 * 3600 * 1000).toISOString(),
            basePrice: 30000,
            isActive: true,
          },
          organizerName: 'Organizer Friend',
          organizerEmail: 'friend@example.com',
          seats: [
            {
              seatId: 'seat-C4',
              seatLabel: 'C4',
              pricePaise: 30000,
              claimedBy: 'Organizer Friend',
              claimedEmail: 'friend@example.com',
              isPaid: true,
              paidAt: new Date().toISOString(),
            },
            {
              seatId: 'seat-C5',
              seatLabel: 'C5',
              pricePaise: 30000,
              isPaid: false,
            },
            {
              seatId: 'seat-C6',
              seatLabel: 'C6',
              pricePaise: 30000,
              isPaid: false,
            },
          ],
          expiresAt: Date.now() + 8 * 60 * 1000,
          status: 'PENDING',
          createdAt: Date.now(),
        };
        setActiveGroupSession(demoSession);
      }
    }
  };

  const fetchMovies = async () => {
    try {
      setLoading(true);
      const data = await api.getMovies(selectedGenre || undefined);
      setMovies(data);
      if (data.length > 0 && !featuredMovie) {
        const heroPick = data.find((m) => Boolean(m.trailerUrl)) || data[0];
        setFeaturedMovie(heroPick);
        setFeaturedIndex(Math.max(0, data.indexOf(heroPick)));
      }
    } catch (err) {
      console.error('Failed to load movies:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchGenres = async () => {
    try {
      const data = await api.getGenres();
      setGenres(data);
    } catch (err) {
      console.error('Failed to load genres:', err);
    }
  };

  const fetchCities = async () => {
    try {
      const data = await api.getCities();
      setCities(data);
    } catch (err) {
      console.error('Failed to load cities:', err);
    }
  };

  const handleSelectMovie = (movie: Movie) => {
    setShowtimeMovie(movie);
  };

  const cycleFeatured = (dir: number) => {
    if (movies.length === 0) return;
    const maxFeatured = Math.min(movies.length, 6);
    const nextIdx = (featuredIndex + dir + maxFeatured) % maxFeatured;
    setFeaturedIndex(nextIdx);
    setFeaturedMovie(movies[nextIdx]);
  };

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-hidden">
      <SunsetScrollBackdrop />
      <FlashlightOverlay active={flashlightMode} />

      <Navbar
        selectedCity={selectedCity}
        cities={cities}
        onSelectCity={setSelectedCity}
        onOpenAuth={() => setShowAuthModal(true)}
        onOpenBookings={() => setShowBookingsModal(true)}
        onOpenAdmin={() => setShowAdminModal(true)}
        onOpenFairExchange={() => setShowFairExchangeModal(true)}
        onOpenAiChat={() => setShowAiChatDrawer(true)}
        flashlightMode={flashlightMode}
        onToggleFlashlight={() => setFlashlightMode((prev) => !prev)}
      />

      {showSuccessBanner && (
        <div className="relative z-20 flex items-center justify-center gap-2 bg-emerald-500 px-6 py-3 text-center text-sm font-bold text-white shadow-lg">
          <CheckCircle size={18} /> Booking Confirmed! Your 3D holographic ticket & QR pass is ready.
        </div>
      )}

      {backendStatus === 'waking' && (
        <div
          role="status"
          className="relative z-20 flex items-center justify-center gap-2 border-b border-amber-500/30 bg-amber-500/15 px-6 py-2 text-center text-xs font-semibold text-amber-200 backdrop-blur-md"
        >
          <Loader2 size={14} className="animate-spin text-amber-300" />
          Waking live booking &amp; AI server (cold start ~30s) — browsing instant catalog while live seats sync...
        </div>
      )}

      <main className="silk-page-enter relative z-10 mx-auto w-full max-w-[1280px] flex-grow px-4 pb-24 pt-7 sm:px-8">
        {/* Interactive 3D Hero Stage */}
        {featuredMovie && (
          <div
            className="hero-banner relative"
            style={{
              backgroundImage: `url(${
                featuredMovie.backdropUrl ||
                featuredMovie.posterUrl ||
                'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=1200&q=80'
              })`,
            }}
          >
            <div className="hero-overlay" />

            {/* Real WebGL Three.js 3D Cinema Stage */}
            <CinemaStageCanvas className="absolute inset-0 z-[2] hidden md:block" />

            {/* Magic UI BorderBeam */}
            <BorderBeam
              size={220}
              duration={10}
              borderWidth={1.5}
              colorFrom="#e50914"
              colorTo="#f59e0b"
            />

            <div className="hero-content relative z-10 flex w-full flex-col justify-between gap-6 md:flex-row md:items-end">
              <div className="max-w-xl">
                <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-red-500/40 bg-red-500/15 px-3 py-1 text-xs font-extrabold uppercase tracking-widest text-red-300 backdrop-blur-md">
                  <Sparkles size={12} /> Featured 3D Screening
                </div>

                <ParticleText>
                  <SparklesText
                    className="mb-2 text-3xl font-black leading-tight text-white sm:text-5xl"
                    colors={{ first: '#e50914', second: '#f59e0b' }}
                    sparklesCount={8}
                  >
                    {featuredMovie.title}
                  </SparklesText>
                </ParticleText>

                <InkReveal revealKey={featuredMovie.id}>
                  <p className="mb-5 line-clamp-3 text-sm text-slate-300 sm:text-base">
                    {featuredMovie.description}
                  </p>
                </InkReveal>

                <div className="flex flex-wrap items-center gap-3">
                  <Shine enableOnHover className="rounded-xl">
                    <button
                      type="button"
                      className="btn btn-secondary rounded-xl px-5 py-3 text-sm font-bold backdrop-blur-md"
                      onClick={() => setTrailerMovie(featuredMovie)}
                    >
                      <Play size={16} fill="#ffffff" /> Watch Trailer
                    </button>
                  </Shine>

                  <ShimmerButton
                    onClick={() => handleSelectMovie(featuredMovie)}
                    shimmerColor="#fecaca"
                    background="linear-gradient(135deg, #e50914, #b90710)"
                    borderRadius="12px"
                    className="px-6 py-3 text-sm font-bold shadow-[0_8px_28px_rgba(229,9,20,0.5)]"
                  >
                    <Film size={16} className="mr-2" /> Book 3D Seats
                  </ShimmerButton>

                  {movies.length > 1 && (
                    <div className="ml-1 flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => cycleFeatured(-1)}
                        aria-label="Previous featured movie"
                        className="rounded-full border border-white/15 bg-black/50 p-2 text-slate-200 backdrop-blur-md transition hover:border-white/40 hover:text-white"
                      >
                        <ChevronLeft size={16} />
                      </button>
                      <button
                        type="button"
                        onClick={() => cycleFeatured(1)}
                        aria-label="Next featured movie"
                        className="rounded-full border border-white/15 bg-black/50 p-2 text-slate-200 backdrop-blur-md transition hover:border-white/40 hover:text-white"
                      >
                        <ChevronRight size={16} />
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {/* Clean Featured Metadata Pills */}
              <div className="liquid-glass flex flex-wrap items-center gap-2.5 self-start rounded-full px-4 py-2 text-xs font-bold md:self-end">
                <span className="flex items-center gap-1.5 whitespace-nowrap text-white">
                  <span className="h-2 w-2 rounded-full bg-emerald-400" />
                  <NumberTicker value={displayedMovies.length || movies.length || 12} className="text-white" /> Movies Live
                </span>
                <span className="text-white/25">•</span>
                <span className="whitespace-nowrap text-amber-300">
                  <NumberTicker value={Math.max(18, cities.length)} className="text-amber-300" /> Cities
                </span>
                <span className="text-white/25">•</span>
                <span className="whitespace-nowrap text-sky-300">
                  <NumberTicker value={10} className="text-sky-300" />m Row Lock
                </span>
              </div>
            </div>
          </div>
        )}

        {/* AI Recommendations Command Box */}
        <AiSearchBox
          onSelectMovieTitle={(title) => {
            const matched = movies.find((m) =>
              m.title.toLowerCase().includes(title.toLowerCase())
            );
            if (matched) handleSelectMovie(matched);
          }}
        />

        {/* Header & Interactive Filters */}
        <div className="mb-6 flex flex-col gap-3.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-2xl font-extrabold text-white">
              <ParticleText>Now Showing ({displayedMovies.length})</ParticleText>
              {selectedGenre && (
                <span className="rounded-full bg-red-500/20 px-3 py-0.5 text-xs font-bold text-red-400">
                  {selectedGenre}
                </span>
              )}
              {selectedLanguage && (
                <span className="rounded-full bg-emerald-500/20 px-3 py-0.5 text-xs font-bold text-emerald-400">
                  {selectedLanguage}
                </span>
              )}
            </h2>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search
                  size={15}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  type="text"
                  className="form-input w-48 py-1.5 pl-9 text-sm sm:w-60"
                  placeholder="Filter by title or genre..."
                  value={searchTerm}
                  onChange={(e) => {
                    setSearchTerm(e.target.value);
                    setVisibleCount(20);
                  }}
                />
              </div>
              <Filter size={16} className="text-slate-400" />
              <select
                className="form-input w-auto py-1.5 text-sm"
                value={selectedGenre}
                onChange={(e) => {
                  setSelectedGenre(e.target.value);
                  setVisibleCount(20);
                }}
                aria-label="Filter by genre"
              >
                <option value="" className="bg-[#0f172a]">
                  All Genres
                </option>
                {genres.map((g) => (
                  <option key={g} value={g} className="bg-[#0f172a]">
                    {g}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Language Pills */}
          <div className="flex gap-2 overflow-x-auto pb-1">
            {[
              { label: '🌏 All Languages', value: '' },
              { label: '🇮🇳 Hindi (Bollywood)', value: 'Hindi' },
              { label: '🇮🇳 Telugu (Tollywood)', value: 'Telugu' },
              { label: '🇮🇳 Tamil (Kollywood)', value: 'Tamil' },
              { label: '🇺🇸 English (Hollywood)', value: 'English' },
            ].map((lang) => {
              const isActive = selectedLanguage === lang.value;
              return (
                <button
                  key={lang.value}
                  type="button"
                  onClick={() => setSelectedLanguage(lang.value)}
                  className={`whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-bold transition ${
                    isActive
                      ? 'border border-emerald-400 bg-emerald-500/20 text-emerald-300 shadow-[0_0_16px_rgba(16,185,129,0.25)]'
                      : 'border border-white/10 bg-white/5 text-slate-300 hover:border-white/25 hover:text-white'
                  }`}
                >
                  {lang.label}
                </button>
              );
            })}
          </div>

          {/* Genre Pills */}
          <div className="flex gap-2 overflow-x-auto pb-1.5">
            <button
              type="button"
              onClick={() => setSelectedGenre('')}
              className={`whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-bold transition ${
                selectedGenre === ''
                  ? 'border border-[#e50914] bg-[#e50914] text-white shadow-[0_0_18px_rgba(229,9,20,0.45)]'
                  : 'border border-white/10 bg-white/5 text-slate-300 hover:border-white/25'
              }`}
            >
              🎬 All Genres
            </button>

            {genres.map((g) => {
              const isActive = selectedGenre.toLowerCase() === g.toLowerCase();
              return (
                <button
                  key={g}
                  type="button"
                  onClick={() => setSelectedGenre(isActive ? '' : g)}
                  className={`whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-bold transition ${
                    isActive
                      ? 'border border-[#e50914] bg-red-500/20 text-red-400'
                      : 'border border-white/10 bg-white/5 text-slate-300 hover:border-white/25 hover:text-white'
                  }`}
                >
                  {g}
                </button>
              );
            })}
          </div>
        </div>

        {/* Movies Grid (paginated cleanly for 60fps smoothness) */}
        {loading ? (
          <div className="py-16 text-center text-slate-400">
            Loading 3D cinema catalog...
          </div>
        ) : displayedMovies.length === 0 ? (
          <div className="py-16 text-center text-slate-400">
            No movies found for selected filters. Try selecting "All Languages" or "All Genres"!
          </div>
        ) : (
          <>
            <div className="movie-grid">
              {visibleMovies.map((movie) => (
                <MovieCard
                  key={movie.id}
                  movie={movie}
                  onSelect={handleSelectMovie}
                  onPlayTrailer={(m) => setTrailerMovie(m)}
                />
              ))}
            </div>

            {visibleCount < displayedMovies.length && (
              <div className="mt-8 flex justify-center">
                <button
                  type="button"
                  onClick={() => setVisibleCount((prev) => prev + 20)}
                  className="btn btn-secondary rounded-full px-6 py-2.5 text-sm font-bold"
                >
                  Show More Movies ({displayedMovies.length - visibleCount} remaining)
                </button>
              </div>
            )}
          </>
        )}
      </main>

      {/* Modals */}
      {showAuthModal && <AuthModal onClose={() => setShowAuthModal(false)} />}
      {showBookingsModal && <MyBookingsModal onClose={() => setShowBookingsModal(false)} />}
      {showAdminModal && (
        <AdminDashboardModal
          onClose={() => setShowAdminModal(false)}
          onRefreshMovies={fetchMovies}
        />
      )}

      {trailerMovie && (
        <TrailerModal movie={trailerMovie} onClose={() => setTrailerMovie(null)} />
      )}

      {showtimeMovie && (
        <ShowtimeModal
          movie={showtimeMovie}
          onClose={() => setShowtimeMovie(null)}
          onSelectShow={(show) => {
            setShowtimeMovie(null);
            setSelectedShow(show);
          }}
          onPlayTrailer={(m) => setTrailerMovie(m)}
        />
      )}

      {selectedShow && (
        <SeatMapModal
          show={selectedShow}
          onClose={() => setSelectedShow(null)}
          onOpenAuth={() => setShowAuthModal(true)}
          onOpenGroupSession={(s) => setActiveGroupSession(s)}
          onSuccess={(booking) => {
            setConfirmedBooking(booking);
            setShowSuccessBanner(true);
            setTimeout(() => setShowSuccessBanner(false), 8000);
          }}
        />
      )}

      {confirmedBooking && (
        <TicketModal
          booking={confirmedBooking}
          onClose={() => setConfirmedBooking(null)}
          onListOnFairExchange={(listing) => {
            setUserResaleListings((prev) => {
              const next = [listing, ...prev.filter((l) => l.id !== listing.id)];
              try {
                localStorage.setItem('cinebook_resale_listings', JSON.stringify(next));
              } catch {}
              return next;
            });
            setShowFairExchangeModal(true);
          }}
        />
      )}

      {showFairExchangeModal && (
        <FairExchangeModal
          userResaleListings={userResaleListings}
          onClose={() => setShowFairExchangeModal(false)}
          onTicketPurchased={(booking) => {
            setConfirmedBooking(booking);
            setShowSuccessBanner(true);
            setTimeout(() => setShowSuccessBanner(false), 8000);
          }}
        />
      )}

      {activeGroupSession && (
        <GroupBookingModal
          session={activeGroupSession}
          onClose={() => setActiveGroupSession(null)}
          onUpdateSession={(updated) => setActiveGroupSession(updated)}
          onCompleteBooking={(finalized) => {
            setActiveGroupSession(null);
            setConfirmedBooking(finalized);
            setShowSuccessBanner(true);
            setTimeout(() => setShowSuccessBanner(false), 8000);
          }}
        />
      )}

      {/* Floating SmoothUI AI Launcher Button */}
      <button
        type="button"
        onClick={() => setShowAiChatDrawer(true)}
        title="Open AI Concierge"
        className="fixed bottom-6 right-6 z-[900] flex items-center gap-2.5 rounded-full border border-red-400/40 bg-gradient-to-r from-[#e50914] to-[#b90710] px-4 py-2.5 text-sm font-bold text-white shadow-[0_10px_30px_rgba(229,9,20,0.5)] transition hover:scale-105 hover:shadow-[0_14px_36px_rgba(229,9,20,0.65)]"
      >
        <SiriOrb
          size="22px"
          colors={{ c1: '#ffffff', c2: '#fde047', c3: '#38bdf8', c4: '#fecaca' }}
        />
        <span>Ask AI</span>
      </button>

      <AIChatDrawer
        isOpen={showAiChatDrawer}
        onClose={() => setShowAiChatDrawer(false)}
        onSelectMovie={(title) => {
          const matched = movies.find((m) =>
            m.title.toLowerCase().includes(title.toLowerCase())
          );
          if (matched) {
            handleSelectMovie(matched);
            setShowAiChatDrawer(false);
          }
        }}
      />
    </div>
  );
}
