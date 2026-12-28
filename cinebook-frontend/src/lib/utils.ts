import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const FALLBACK_POSTER_URL =
  'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&q=80';

const ALLOWED_POSTER_ORIGINS: Record<string, string> = {
  'image.tmdb.org': 'https://image.tmdb.org',
  'images.unsplash.com': 'https://images.unsplash.com',
  'm.media-amazon.com': 'https://m.media-amazon.com',
  'placehold.co': 'https://placehold.co',
};

/**
 * Normalizes and validates external movie poster URLs against an explicit allowlist.
 * Reconstructs URLs from constant origins so DOM taint cannot propagate to img[src].
 */
export function sanitizePosterUrl(rawUrl?: string | null): string {
  if (!rawUrl || typeof rawUrl !== 'string') {
    return FALLBACK_POSTER_URL;
  }
  const trimmed = rawUrl.trim();
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) {
    const safePath = trimmed.replace(/[^\w\-./?=&%]/g, '');
    return safePath || FALLBACK_POSTER_URL;
  }
  try {
    const parsed = new URL(trimmed);
    const baseOrigin =
      parsed.protocol === 'https:'
        ? ALLOWED_POSTER_ORIGINS[parsed.hostname.toLowerCase()]
        : undefined;
    if (!baseOrigin) {
      return FALLBACK_POSTER_URL;
    }
    return new URL(parsed.pathname + parsed.search, baseOrigin).toString();
  } catch {
    return FALLBACK_POSTER_URL;
  }
}

const ALPHANUMERIC_UPPER = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';

/**
 * Generates a short uppercase alphanumeric identifier using Web Crypto CSPRNG.
 */
export function generateSecureCode(length = 5): string {
  const bytes = new Uint8Array(length);
  globalThis.crypto.getRandomValues(bytes);
  let out = '';
  for (let i = 0; i < bytes.length; i++) {
    out += ALPHANUMERIC_UPPER[bytes[i] % ALPHANUMERIC_UPPER.length];
  }
  return out;
}
