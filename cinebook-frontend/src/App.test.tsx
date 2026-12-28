import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { App } from './App';
import { AuthProvider } from './context/AuthContext';
import { MovieCard } from './components/MovieCard';
import { AiSearchBox } from './components/AiSearchBox';
import { SeatMapModal } from './components/SeatMapModal';
import { TrailerModal } from './components/TrailerModal';
import { FairExchangeModal } from './components/booking/FairExchangeModal';
import { GroupBookingModal } from './components/booking/GroupBookingModal';
import { api, BackendStatus } from './services/api';
import {
  ParticleText,
  InkReveal,
  GlassShatterBurst,
} from './components/fx/CinematicEffects';
import { Movie, Show, GroupBookingSession } from './types';

const SAMPLE_MOVIE: Movie = {
  id: 'm-1',
  title: 'Interstellar',
  description: 'A team of explorers travel through a wormhole in space.',
  durationMinutes: 169,
  genre: 'Sci-Fi, Adventure',
  language: 'English',
  posterUrl: 'https://example.com/poster.jpg',
  rating: 8.7,
  releaseDate: '2014-11-07',
  isActive: true,
};

describe('CineBook 3D UI Suite', () => {
  it('renders App component within AuthProvider without crashing even without WebGL', () => {
    const { container } = render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );
    expect(container).toBeDefined();
    expect(screen.getAllByText(/Cine/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Now Showing/i)).toBeInTheDocument();
  });

  it('renders 3D MovieCard with trailer and book actions', () => {
    const onSelect = vi.fn();
    const onPlayTrailer = vi.fn();
    render(
      <MovieCard
        movie={SAMPLE_MOVIE}
        onSelect={onSelect}
        onPlayTrailer={onPlayTrailer}
      />
    );
    expect(screen.getByText('Interstellar')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Trailer'));
    expect(onPlayTrailer).toHaveBeenCalledWith(SAMPLE_MOVIE);
    fireEvent.click(screen.getByText(/Book 3D/i));
    expect(onSelect).toHaveBeenCalledWith(SAMPLE_MOVIE);
  });

  it('renders AiSearchBox with AI Concierge branding', () => {
    render(<AiSearchBox />);
    expect(screen.getByText(/CineBook AI Concierge/i)).toBeInTheDocument();
    expect(screen.getByText(/AI Movie Finder/i)).toBeInTheDocument();
    expect(screen.getByText(/Evening Itinerary/i)).toBeInTheDocument();
  });

  it('renders SeatMapModal with 3D Auditorium, POV toggle, and 2D Grid switch', async () => {
    const sampleShow: Show = {
      id: 'show-test-1',
      movie: SAMPLE_MOVIE,
      screen: {
        id: 'scr-1',
        name: 'IMAX Screen 1',
        totalRows: 5,
        totalColumns: 8,
        theater: {
          id: 'th-1',
          name: "PVR IMAX Director's Cut",
          city: 'Mumbai',
          address: 'Lower Parel',
        },
      },
      startTime: new Date().toISOString(),
      endTime: new Date(Date.now() + 7200000).toISOString(),
      basePrice: 30000,
      isActive: true,
    };

    render(
      <AuthProvider>
        <SeatMapModal
          show={sampleShow}
          onClose={vi.fn()}
          onSuccess={vi.fn()}
          onOpenAuth={vi.fn()}
        />
      </AuthProvider>
    );

    expect(await screen.findByText(/3D Auditorium/i)).toBeInTheDocument();
    expect(screen.getByText(/2D Grid/i)).toBeInTheDocument();
    expect(screen.getByText(/Preview Seat POV/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText(/View from Seat/i)).toBeInTheDocument();
    });
  });

  it('renders FairExchangeModal as an interactive modal overlay with listings and waitlist', () => {
    render(
      <AuthProvider>
        <FairExchangeModal onClose={vi.fn()} onTicketPurchased={vi.fn()} />
      </AuthProvider>
    );
    expect(screen.getByText(/CineBook Fair Exchange/i)).toBeInTheDocument();
    expect(screen.getByText(/Available Resale Tickets/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Buy Resale Ticket/i).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText(/Sold-Out Show Waitlist/i));
    expect(screen.getByText(/Join Priority Waitlist/i)).toBeInTheDocument();
  });

  it('renders GroupBookingModal with seat shares and settle remaining flow', () => {
    const sampleSession: GroupBookingSession = {
      groupId: 'GRP-TEST-1',
      show: {
        id: 'show-1',
        movie: SAMPLE_MOVIE,
        screen: {
          id: 'scr-1',
          name: 'IMAX Screen 1',
          totalRows: 5,
          totalColumns: 8,
          theater: {
            id: 'th-1',
            name: 'PVR IMAX',
            city: 'Mumbai',
            address: 'Lower Parel',
          },
        },
        startTime: new Date().toISOString(),
        endTime: new Date(Date.now() + 7200000).toISOString(),
        basePrice: 30000,
        isActive: true,
      },
      organizerName: 'Alice',
      organizerEmail: 'alice@example.com',
      seats: [
        {
          seatId: 's-1',
          seatLabel: 'C4',
          pricePaise: 30000,
          claimedBy: 'Alice',
          claimedEmail: 'alice@example.com',
          isPaid: true,
        },
        {
          seatId: 's-2',
          seatLabel: 'C5',
          pricePaise: 30000,
          isPaid: false,
        },
      ],
      expiresAt: Date.now() + 600000,
      status: 'PENDING',
      createdAt: Date.now(),
    };

    render(
      <AuthProvider>
        <GroupBookingModal
          session={sampleSession}
          onClose={vi.fn()}
          onUpdateSession={vi.fn()}
          onCompleteBooking={vi.fn()}
        />
      </AuthProvider>
    );
    expect(screen.getByText(/Split & Hold with Friends/i)).toBeInTheDocument();
    expect(screen.getByText(/SEATS STATUS \(1\/2 PAID\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Settle Remaining/i)).toBeInTheDocument();
  });

  it('hydrates live catalog and updates BackendStatus from waking to ready cleanly', async () => {
    const statuses: BackendStatus[] = [];
    const unsubscribe = api.onBackendStatusChange((s) => statuses.push(s));
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ success: true, data: [SAMPLE_MOVIE] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const live = await api.hydrateLiveMovies();
    expect(live).toHaveLength(1);
    expect(live?.[0].title).toBe('Interstellar');
    expect(statuses).toContain('waking');
    expect(statuses).toContain('ready');

    fetchSpy.mockRestore();
    unsubscribe();
  });

  it('toggles Flashlight Torch mode and renders ParticleText, InkReveal, and GlassShatterBurst cleanly', () => {
    const { container } = render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );
    const torchBtn = screen.getByRole('button', { name: /Torch/i });
    expect(container.querySelector('.fx-flashlight-overlay')).toBeNull();
    fireEvent.click(torchBtn);
    expect(container.querySelector('.fx-flashlight-overlay')).not.toBeNull();
    expect(screen.getByText(/Torch On/i)).toBeInTheDocument();

    const { container: fxContainer } = render(
      <div>
        <ParticleText>Cinema Title</ParticleText>
        <InkReveal revealKey="k1">Ink Story</InkReveal>
        <GlassShatterBurst active />
      </div>
    );
    expect(fxContainer.querySelectorAll('.fx-particle-dot').length).toBe(6);
    expect(fxContainer.querySelectorAll('.fx-glass-shard').length).toBe(6);
    expect(screen.getByText('Ink Story')).toBeInTheDocument();
  });

  it('renders graceful YouTube link fallback instead of broken listType=search iframe when trailerUrl is missing', () => {
    const noTrailerMovie: Movie = {
      ...SAMPLE_MOVIE,
      title: 'Regional Indie Release',
      trailerUrl: undefined,
    };
    const { container } = render(
      <TrailerModal movie={noTrailerMovie} onClose={vi.fn()} />
    );
    expect(container.querySelector('iframe')).toBeNull();
    expect(screen.getByText(/Watch Trailer on YouTube/i)).toBeInTheDocument();
  });
});
