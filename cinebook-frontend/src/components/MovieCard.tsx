import React, { useState } from 'react';
import { Star, Clock, Ticket, Play } from 'lucide-react';
import { Movie } from '../types';
import { BorderBeam } from '@/components/ui/border-beam';
import { PondRippleLayer, usePondRipple } from './fx/CinematicEffects';

interface MovieCardProps {
  movie: Movie;
  onSelect: (movie: Movie) => void;
  onPlayTrailer?: (movie: Movie) => void;
}

export const MovieCard: React.FC<MovieCardProps> = ({
  movie,
  onSelect,
  onPlayTrailer,
}) => {
  const [hovered, setHovered] = useState(false);
  const { ripples, triggerRipple } = usePondRipple();

  return (
    <div
      className="movie-card group relative overflow-hidden border border-white/10 bg-gradient-to-b from-slate-900/90 to-[#090b12]/95 shadow-[0_12px_28px_rgba(0,0,0,0.45)] transition-transform duration-200 ease-out hover:-translate-y-1.5 hover:border-red-500/45 hover:shadow-[0_18px_36px_rgba(229,9,20,0.18)]"
      onClick={(e) => {
        triggerRipple(e);
        onSelect(movie);
      }}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <PondRippleLayer ripples={ripples} />
      {hovered && (
        <BorderBeam
          size={110}
          duration={4}
          borderWidth={1.5}
          colorFrom="#e50914"
          colorTo="#f59e0b"
        />
      )}

      <div className="movie-poster-wrap block w-full">
        <img
          src={
            movie.posterUrl ||
            'https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?w=500&q=80'
          }
          alt={movie.title}
          loading="lazy"
        />
        {movie.language && (
          <span className="absolute left-2.5 top-2.5 rounded-full border border-white/15 bg-black/75 px-2.5 py-0.5 text-[11px] font-bold text-slate-200 backdrop-blur-md">
            {movie.language}
          </span>
        )}
        {movie.rating ? (
          <div className="rating-badge">
            <Star size={13} fill="#f59e0b" color="#f59e0b" />
            {movie.rating.toFixed(1)}
          </div>
        ) : null}
      </div>

      <div className="movie-info relative z-10">
        <h3 className="movie-title text-white">{movie.title}</h3>
        <div className="movie-meta">
          <span className="truncate">{movie.genre}</span>
          <span>•</span>
          <span className="flex shrink-0 items-center gap-1">
            <Clock size={12} /> {movie.durationMinutes}m
          </span>
        </div>

        <div className="mt-3 flex gap-1.5">
          {onPlayTrailer && (
            <button
              type="button"
              className="btn btn-secondary flex-1 rounded-lg px-2 py-2 text-xs"
              onClick={(e) => {
                e.stopPropagation();
                onPlayTrailer(movie);
              }}
            >
              <Play size={12} fill="#ffffff" /> Trailer
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary flex-[1.4] rounded-lg px-2.5 py-2 text-xs font-bold"
            onClick={(e) => {
              e.stopPropagation();
              onSelect(movie);
            }}
          >
            <Ticket size={13} /> Book 3D
          </button>
        </div>
      </div>
    </div>
  );
};
