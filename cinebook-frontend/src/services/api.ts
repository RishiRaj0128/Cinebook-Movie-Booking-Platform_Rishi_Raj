import {
  AuthResponse,
  Booking,
  HoldSeatsResponse,
  Movie,
  PaymentOrderResponse,
  Show,
  ShowSeat,
  Theater,
  AiChatResponse,
} from '../types';
import { FALLBACK_MOVIES } from './fallbackMovies';

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  'https://cinebook-movie-booking-platform-rishi-raj.onrender.com/api';

export type BackendStatus = 'idle' | 'waking' | 'ready' | 'offline';
type StatusListener = (status: BackendStatus) => void;

const statusListeners = new Set<StatusListener>();
let currentBackendStatus: BackendStatus = 'idle';
let lastCatalogFromFallback = false;

function setBackendStatus(next: BackendStatus) {
  if (currentBackendStatus === next) return;
  currentBackendStatus = next;
  statusListeners.forEach((cb) => cb(next));
}

function filterReleasedMovies(list: Movie[]): Movie[] {
  const todayIso = new Date().toISOString().slice(0, 10);
  return list.filter((m) => !m.releaseDate || m.releaseDate <= todayIso);
}

function isTestMode(): boolean {
  return typeof import.meta !== 'undefined' && import.meta.env?.MODE === 'test';
}

/**
 * Fetches an idempotent GET endpoint with bounded backoff retries on Render cold-start statuses (502/503/504/abort).
 */
async function fetchWithColdStartRetry(
  url: string,
  init: RequestInit = {},
  timeoutMs = 25000,
  maxAttempts = 3
): Promise<Response> {
  if (isTestMode()) {
    return fetch(url, init);
  }
  let lastError: unknown;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...init, signal: controller.signal });
      clearTimeout(timer);
      if ((res.status === 502 || res.status === 503 || res.status === 504) && attempt < maxAttempts) {
        setBackendStatus('waking');
        await new Promise((r) => setTimeout(r, attempt * 3500));
        continue;
      }
      if (res.ok) {
        setBackendStatus('ready');
      }
      return res;
    } catch (err) {
      clearTimeout(timer);
      lastError = err;
      if (attempt < maxAttempts) {
        setBackendStatus('waking');
        await new Promise((r) => setTimeout(r, attempt * 3500));
      }
    }
  }
  throw lastError instanceof Error ? lastError : new Error('Backend wake-up request failed');
}

function getHeaders(): HeadersInit {
  const token = localStorage.getItem('token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers as unknown as HeadersInit;
}

async function handleResponse<T>(res: Response): Promise<T> {
  const text = await res.text();
  let json: any = {};

  if (text && text.trim().length > 0) {
    try {
      json = JSON.parse(text);
    } catch (e) {
      throw new Error(
        `Server response error (${res.status}): ${text.substring(0, 150)}`
      );
    }
  }

  if (res.status === 401 || res.status === 403) {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    throw new Error(
      json.message ||
        json.error ||
        'Authentication required or session expired. Please sign in again.'
    );
  }

  if (!res.ok || (json && json.success === false)) {
    throw new Error(
      json.message ||
        json.error ||
        `API Request failed with status ${res.status}`
    );
  }

  return json.data !== undefined ? json.data : json;
}

export const api = {
  onBackendStatusChange(listener: StatusListener): () => void {
    statusListeners.add(listener);
    listener(currentBackendStatus);
    return () => {
      statusListeners.delete(listener);
    };
  },

  wasLastCatalogFallback(): boolean {
    return lastCatalogFromFallback;
  },

  // Auth
  async register(data: any): Promise<AuthResponse> {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse<AuthResponse>(res);
  },

  async login(data: any): Promise<AuthResponse> {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse<AuthResponse>(res);
  },

  // Movies
  async getMovies(genre?: string, language?: string): Promise<Movie[]> {
    const params = new URLSearchParams();
    if (genre) params.append('genre', genre);
    if (language) params.append('language', language);
    lastCatalogFromFallback = false;

    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), isTestMode() ? 500 : 3500);
      const res = await fetch(`${API_BASE}/movies?${params.toString()}`, {
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      const data = filterReleasedMovies(await handleResponse<Movie[]>(res));
      if (data && data.length > 0) {
        setBackendStatus('ready');
        try {
          localStorage.setItem('cinebook_cached_movies', JSON.stringify(data));
        } catch {}
        return data;
      }
    } catch {
      // Backend cold starting or offline; fall back immediately for instant paint
      lastCatalogFromFallback = true;
    }

    // Try cached movies from previous load
    try {
      const cached = localStorage.getItem('cinebook_cached_movies');
      if (cached) {
        let list: Movie[] = filterReleasedMovies(JSON.parse(cached));
        if (genre)
          list = list.filter((m) =>
            m.genre.toLowerCase().includes(genre.toLowerCase())
          );
        if (language)
          list = list.filter(
            (m) => m.language?.toLowerCase() === language.toLowerCase()
          );
        if (list.length > 0) return list;
      }
    } catch {}

    // Return instant fallback catalog
    let fallback = [...FALLBACK_MOVIES];
    if (genre)
      fallback = fallback.filter((m) =>
        m.genre.toLowerCase().includes(genre.toLowerCase())
      );
    if (language)
      fallback = fallback.filter(
        (m) => m.language.toLowerCase() === language.toLowerCase()
      );
    return fallback;
  },

  /**
   * Performs a single background wake-up sync (up to ~65s total) when initial getMovies() hit a cold start.
   * Does not loop after success/failure.
   */
  async hydrateLiveMovies(genre?: string, language?: string): Promise<Movie[] | null> {
    const params = new URLSearchParams();
    if (genre) params.append('genre', genre);
    if (language) params.append('language', language);
    setBackendStatus('waking');
    try {
      const res = await fetchWithColdStartRetry(`${API_BASE}/movies?${params.toString()}`, {}, 65000, 2);
      const data = filterReleasedMovies(await handleResponse<Movie[]>(res));
      if (data && data.length > 0) {
        lastCatalogFromFallback = false;
        setBackendStatus('ready');
        try {
          localStorage.setItem('cinebook_cached_movies', JSON.stringify(data));
        } catch {}
        return data;
      }
    } catch {
      setBackendStatus('offline');
    }
    return null;
  },

  async getMovieById(id: string): Promise<Movie> {
    try {
      const res = await fetch(`${API_BASE}/movies/${id}`);
      return await handleResponse<Movie>(res);
    } catch {
      const found = FALLBACK_MOVIES.find((m) => m.id === id);
      if (found) return found;
      throw new Error('Movie not found');
    }
  },

  async getGenres(): Promise<string[]> {
    try {
      const res = await fetch(`${API_BASE}/movies/genres`);
      const genres = await handleResponse<string[]>(res);
      if (genres && genres.length > 0) return genres;
    } catch {}
    return [
      'Action',
      'Drama',
      'Sci-Fi',
      'Comedy',
      'Thriller',
      'Horror',
      'Adventure',
      'Fantasy',
    ];
  },

  async getLanguages(): Promise<string[]> {
    try {
      const res = await fetch(`${API_BASE}/movies/languages`);
      const langs = await handleResponse<string[]>(res);
      if (langs && langs.length > 0) return langs;
    } catch {}
    return ['Hindi', 'Telugu', 'Tamil', 'English'];
  },

  // Theaters & Shows
  async getTheaters(city?: string): Promise<Theater[]> {
    const params = city ? `?city=${encodeURIComponent(city)}` : '';
    const res = await fetchWithColdStartRetry(`${API_BASE}/theaters${params}`);
    return handleResponse<Theater[]>(res);
  },

  async getCities(): Promise<string[]> {
    const res = await fetchWithColdStartRetry(`${API_BASE}/theaters/cities`);
    return handleResponse<string[]>(res);
  },

  async getShows(movieId: string, date: string): Promise<Show[]> {
    const res = await fetchWithColdStartRetry(
      `${API_BASE}/shows?movieId=${movieId}&date=${date}`
    );
    return handleResponse<Show[]>(res);
  },

  async getShowById(id: string): Promise<Show> {
    const res = await fetchWithColdStartRetry(`${API_BASE}/shows/${id}`);
    return handleResponse<Show>(res);
  },

  async getSeatMap(showId: string): Promise<ShowSeat[]> {
    const res = await fetchWithColdStartRetry(`${API_BASE}/shows/${showId}/seats`);
    return handleResponse<ShowSeat[]>(res);
  },

  // Booking & Concurrency Seat Lock
  async holdSeats(
    showId: string,
    showSeatIds: string[]
  ): Promise<HoldSeatsResponse> {
    const res = await fetch(`${API_BASE}/shows/hold-seats`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ showId, showSeatIds }),
    });
    return handleResponse<HoldSeatsResponse>(res);
  },

  async createBooking(showId: string, showSeatIds: string[]): Promise<Booking> {
    const res = await fetch(`${API_BASE}/bookings`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify({ showId, showSeatIds }),
    });
    return handleResponse<Booking>(res);
  },

  getLocalBookings(): Booking[] {
    try {
      const stored = localStorage.getItem('cinebook_local_bookings');
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  },

  saveLocalBooking(booking: Booking): void {
    try {
      const current = api.getLocalBookings();
      const filtered = current.filter((b) => b.id !== booking.id);
      localStorage.setItem(
        'cinebook_local_bookings',
        JSON.stringify([booking, ...filtered])
      );
    } catch (e) {
      console.error('Failed to save local booking:', e);
    }
  },

  removeLocalBooking(bookingId: string): void {
    try {
      const current = api.getLocalBookings();
      const filtered = current.filter((b) => b.id !== bookingId);
      localStorage.setItem('cinebook_local_bookings', JSON.stringify(filtered));
    } catch (e) {
      console.error('Failed to remove local booking:', e);
    }
  },

  async getUserBookings(): Promise<Booking[]> {
    const local = api.getLocalBookings();
    try {
      const res = await fetch(`${API_BASE}/bookings`, {
        headers: getHeaders(),
      });
      const remote = await handleResponse<Booking[]>(res);
      // Merge remote and local bookings, avoiding duplicates
      const remoteIds = new Set(remote.map((b) => b.id));
      const uniqueLocal = local.filter((b) => !remoteIds.has(b.id));
      return [...remote, ...uniqueLocal];
    } catch (e) {
      return local;
    }
  },

  async getPublicBooking(bookingId: string): Promise<Booking> {
    // Check local bookings first
    const local = api.getLocalBookings().find((b) => b.id === bookingId);
    if (local) return local;

    interface PublicBookingDto {
      id: string;
      status: Booking['status'];
      movieTitle?: string;
      showTime?: string;
      theater?: string;
      seatLabels?: string[];
    }

    const res = await fetch(
      `${API_BASE}/bookings/public/${encodeURIComponent(bookingId)}`
    );
    const data = await handleResponse<PublicBookingDto & Partial<Booking>>(res);
    if (data && data.movieTitle !== undefined) {
      return {
        id: data.id,
        user: {
          id: '',
          email: 'Verified Gate Pass',
          fullName: 'Ticket Holder',
          role: 'CUSTOMER',
        },
        status: data.status,
        totalAmount: 0,
        createdAt: data.showTime || new Date().toISOString(),
        show: {
          id: data.id,
          startTime: data.showTime || '',
          endTime: data.showTime || '',
          basePrice: 0,
          isActive: true,
          movie: {
            id: data.id,
            title: data.movieTitle,
            description: '',
            durationMinutes: 0,
            genre: '',
            language: '',
            posterUrl: '',
            backdropUrl: '',
            trailerUrl: '',
            rating: 0,
            releaseDate: '',
            isActive: true,
          },
          screen: {
            id: data.id,
            name: 'Auditorium',
            totalRows: 0,
            totalColumns: 0,
            theater: {
              id: data.id,
              name: data.theater || 'CineBook Theater',
              city: '',
              address: '',
            },
          },
        },
        bookingSeats: (data.seatLabels || []).map((label: string, idx: number) => ({
          id: `pub-seat-${idx}`,
          showSeat: {
            id: `pub-ss-${idx}`,
            showId: data.id,
            price: 0,
            status: 'BOOKED',
            seat: {
              id: `pub-s-${idx}`,
              rowLabel: label.replace(/[0-9]/g, ''),
              seatNumber: Number(label.replace(/[^0-9]/g, '')) || 0,
              seatType: 'REGULAR',
            },
          },
        })),
      };
    }
    return data as Booking;
  },

  async cancelBooking(bookingId: string): Promise<void> {
    api.removeLocalBooking(bookingId);
    try {
      const res = await fetch(
        `${API_BASE}/bookings/${encodeURIComponent(bookingId)}/cancel`,
        {
          method: 'POST',
          headers: getHeaders(),
        }
      );
      await handleResponse<void>(res);
    } catch (e) {
      // Local removal succeeded
    }
  },

  // Payments
  async createPaymentOrder(bookingId: string): Promise<PaymentOrderResponse> {
    const res = await fetch(
      `${API_BASE}/payments/create-order?bookingId=${bookingId}`,
      {
        method: 'POST',
        headers: getHeaders(),
      }
    );
    return handleResponse<PaymentOrderResponse>(res);
  },

  async verifyPayment(data: {
    bookingId: string;
    razorpayOrderId: string;
    razorpayPaymentId: string;
    razorpaySignature: string;
  }): Promise<boolean> {
    const res = await fetch(`${API_BASE}/payments/verify`, {
      method: 'POST',
      headers: getHeaders(),
      body: JSON.stringify(data),
    });
    return handleResponse<boolean>(res);
  },

  // Spring AI Recommendations (Legacy)
  async getAiRecommendations(query: string): Promise<string> {
    const res = await fetch(
      `${API_BASE}/ai/recommend?query=${encodeURIComponent(query)}`,
      {
        method: 'POST',
        headers: getHeaders(),
      }
    );
    return handleResponse<string>(res);
  },

  // ===== CineBook Agentic AI Platform APIs =====
  async searchAiMovies(query: string, genre?: string, limit: number = 10): Promise<any> {
    const res = await fetch(`${API_BASE}/ai/search`, {
      method: 'POST',
      headers: { ...getHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, genre, limit, hybrid: true }),
    });
    return handleResponse<any>(res);
  },

  async sendAiChat(message: string, sessionId?: string): Promise<AiChatResponse> {
    const res = await fetch(`${API_BASE}/ai/chat`, {
      method: 'POST',
      headers: { ...getHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, sessionId }),
    });
    return handleResponse<AiChatResponse>(res);
  },

  async sendAiChatMessage(params: {
    message: string;
    sessionId?: string;
    userId?: string;
  }): Promise<{
    sessionId: string;
    reply: string;
    toolCalls: any[];
    recommendedMovies: any[];
  }> {
    const res = await fetch(`${API_BASE}/ai/chat`, {
      method: 'POST',
      headers: { ...getHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    const data = await handleResponse<AiChatResponse>(res);
    return {
      sessionId: data.sessionId,
      reply: data.content,
      toolCalls: data.toolCalls || [],
      recommendedMovies: data.recommendedMovies || [],
    };
  },

  async getAiUserRecommendations(userId: string, limit: number = 5): Promise<any> {
    const res = await fetch(`${API_BASE}/ai/recommendations/${userId}?limit=${limit}`, {
      headers: getHeaders(),
    });
    return handleResponse<any>(res);
  },

  async submitAiFeedback(data: {
    movieId: string;
    feedbackType: string;
    recommendationEventId?: string;
    rating?: number;
    comment?: string;
  }): Promise<any> {
    const res = await fetch(`${API_BASE}/ai/feedback`, {
      method: 'POST',
      headers: { ...getHeaders(), 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse<any>(res);
  },

  // TMDB Import (Admin)
  async importTmdbMovie(tmdbId: number): Promise<Movie> {
    const res = await fetch(`${API_BASE}/tmdb/import/${tmdbId}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse<Movie>(res);
  },

  async syncTmdbMovies(pages: number = 2): Promise<{ message?: string }> {
    const res = await fetch(`${API_BASE}/tmdb/sync?pages=${pages}`, {
      method: 'POST',
      headers: getHeaders(),
    });
    return handleResponse<{ message?: string }>(res);
  },
};
