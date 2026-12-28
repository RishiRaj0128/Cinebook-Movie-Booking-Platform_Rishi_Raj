import React, { useState } from 'react';
import { X, Download, ShieldCheck, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import { TextureCard, TextureCardContent } from '@/components/ui/texture-card';

interface AdminDashboardModalProps {
  onClose: () => void;
  onRefreshMovies: () => void;
}

export const AdminDashboardModal: React.FC<AdminDashboardModalProps> = ({
  onClose,
  onRefreshMovies,
}) => {
  const [tmdbId, setTmdbId] = useState('');
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [message, setMessage] = useState('');

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tmdbId) return;

    setLoading(true);
    setMessage('');
    try {
      const movie = await api.importTmdbMovie(parseInt(tmdbId, 10));
      setMessage(`Successfully imported "${movie.title}"!`);
      onRefreshMovies();
    } catch (err: any) {
      setMessage(`Import failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleBulkSync = async () => {
    setSyncing(true);
    setMessage('');
    try {
      const data = await api.syncTmdbMovies(2);
      setMessage(
        data?.message || `Successfully synced popular movies from TMDB!`
      );
      onRefreshMovies();
    } catch (err: any) {
      setMessage(`TMDB sync failed: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-content"
        style={{ maxWidth: 540 }}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          style={{
            position: 'absolute',
            top: 16,
            right: 16,
            background: 'none',
            border: 'none',
            color: '#9ca3af',
            cursor: 'pointer',
          }}
        >
          <X size={20} />
        </button>

        <h2
          style={{
            fontSize: '1.5rem',
            fontWeight: 800,
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
          }}
        >
          <ShieldCheck color="#e50914" /> Admin Control Panel
        </h2>

        {/* Quick Bulk TMDB Sync */}
        <TextureCard className="mb-5 bg-slate-900/70">
          <TextureCardContent className="p-5">
            <h3 className="mb-2 flex items-center gap-1.5 text-base font-bold text-white">
              <RefreshCw size={16} /> Fetch Popular Movies Live from TMDB
            </h3>
            <p className="mb-4 text-sm text-slate-400">
              Automatically fetches and imports top trending movies directly from
              TMDB API across all genres.
            </p>
            <button
              className="btn btn-primary w-full"
              onClick={handleBulkSync}
              disabled={syncing}
            >
              {syncing
                ? 'Fetching TMDB Movies...'
                : '⚡ Bulk Sync Top Movies from TMDB'}
            </button>
          </TextureCardContent>
        </TextureCard>

        {/* Import single movie by ID */}
        <TextureCard className="bg-slate-900/70">
          <TextureCardContent className="p-5">
            <h3 className="mb-3 flex items-center gap-1.5 text-base font-bold text-white">
              <Download size={16} /> Import Specific Movie by TMDB ID
            </h3>
            <form onSubmit={handleImport} className="flex gap-2.5">
              <input
                type="number"
                className="form-input"
                placeholder="e.g. 550, 27205, 299536"
                value={tmdbId}
                onChange={(e) => setTmdbId(e.target.value)}
                required
              />
              <button
                type="submit"
                className="btn btn-secondary"
                disabled={loading}
              >
                {loading ? 'Importing...' : 'Import'}
              </button>
            </form>

            {message && (
              <div
                className={`mt-4 text-sm ${
                  message.includes('failed') ? 'text-red-400' : 'text-emerald-400'
                }`}
              >
                {message}
              </div>
            )}
          </TextureCardContent>
        </TextureCard>
      </div>
    </div>
  );
};
