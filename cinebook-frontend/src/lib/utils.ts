import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const FALLBACK_POSTER_URL =
  'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&q=80';

const ALLOWED_POSTER_BASES = [
  'https://image.tmdb.org/',
  'https://images.unsplash.com/',
  'https://m.media-amazon.com/',
  'https://placehold.co/',
] as const;

const SAFE_PATH_REGEX = /^\/[A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)*$/;

/**
 * Normalizes and validates external movie poster URLs against an explicit allowlist.
 * Reconstructs URLs from constant origins and validated path segments without dynamic query parameters.
 */
export function sanitizePosterUrl(rawUrl?: string | null): string {
  if (!rawUrl || typeof rawUrl !== 'string') {
    return FALLBACK_POSTER_URL;
  }
  try {
    const parsed = new URL(rawUrl.trim());
    if (parsed.protocol !== 'https:') {
      return FALLBACK_POSTER_URL;
    }
    const base = ALLOWED_POSTER_BASES.find(
      (originBase) => parsed.origin + '/' === originBase
    );
    const pathMatch = SAFE_PATH_REGEX.exec(parsed.pathname);
    if (!base || !pathMatch || pathMatch[0].includes('..')) {
      return FALLBACK_POSTER_URL;
    }
    const cleanRelative = pathMatch[0].slice(1);
    const rebuilt =
      base === 'https://images.unsplash.com/'
        ? `${base}${cleanRelative}?w=500&q=80`
        : `${base}${cleanRelative}`;
    if (
      rebuilt.startsWith('https://image.tmdb.org/') ||
      rebuilt.startsWith('https://images.unsplash.com/') ||
      rebuilt.startsWith('https://m.media-amazon.com/') ||
      rebuilt.startsWith('https://placehold.co/')
    ) {
      return rebuilt;
    }
    return FALLBACK_POSTER_URL;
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
