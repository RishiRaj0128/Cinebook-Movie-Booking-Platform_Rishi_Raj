import React, { useState } from 'react';
import { Sparkles, Search, Loader2, Heart, Film } from 'lucide-react';
import { api } from '../services/api';
import SiriOrb from '@/components/smoothui/siri-orb';
import { BorderBeam } from '@/components/ui/border-beam';
import ParticleButton from '@/components/kokonutui/particle-button';
import { InkReveal } from './fx/CinematicEffects';
import {
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContents,
  TabsContent,
} from '@/components/animate-ui/components/radix/tabs';

interface AiSearchBoxProps {
  onSelectMovieTitle?: (title: string) => void;
}

export const AiSearchBox: React.FC<AiSearchBoxProps> = ({ onSelectMovieTitle }) => {
  const [activeTab, setActiveTab] = useState<'recommend' | 'itinerary'>('recommend');
  const [query, setQuery] = useState('');
  const [result, setResult] = useState('');
  const [loading, setLoading] = useState(false);

  const itineraryPresets = [
    {
      label: '🌹 Romantic Date Night',
      query:
        'Plan a romantic date night in Mumbai: Italian dinner at 7 PM, followed by a lighthearted or romantic movie at 8:30 PM, interval snacks, and rooftop gelato.',
    },
    {
      label: '⚡ Action Night with Friends',
      query:
        'Plan a high-energy evening with friends: Burgers & craft shakes, high-octane action thriller at IMAX, queso nachos at interval, and late-night diner.',
    },
    {
      label: '👨‍👩‍👧 Family Matinee with Kids',
      query:
        'Plan a relaxing family Sunday outing: Kids friendly pizza lunch, animated or family adventure movie around 2 PM, and churros at interval.',
    },
    {
      label: '🌙 Late Night Cinephile',
      query:
        'Plan a late-night solo/cinephile experience: Atmospheric cafe for reading, gripping mystery or neo-noir movie after 10 PM, and 24/7 coffee stop.',
    },
  ];

  const handleSearch = async (overrideQuery?: string) => {
    const q = overrideQuery || query;
    if (!q.trim()) return;

    setLoading(true);
    setResult('');
    try {
      const response = await api.getAiRecommendations(q);
      setResult(response);
    } catch {
      setResult(
        'Failed to connect to CineBook AI concierge. Please check your query or try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    handleSearch();
  };

  return (
    <div className="ai-box liquid-glass relative overflow-hidden border border-red-500/30 bg-gradient-to-br from-[#121626]/95 via-[#0a0d18]/95 to-[#0d111f]/95 shadow-[0_24px_60px_rgba(0,0,0,0.6)]">
      <BorderBeam
        size={150}
        duration={8}
        borderWidth={1.25}
        colorFrom="#e50914"
        colorTo="#38bdf8"
      />

      <Tabs
        value={activeTab}
        onValueChange={(v) => setActiveTab(v as 'recommend' | 'itinerary')}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <SiriOrb
              size="38px"
              state={loading ? 'thinking' : 'idle'}
              colors={{ c1: '#e50914', c2: '#f59e0b', c3: '#38bdf8', c4: '#ec4899' }}
            />
            <div>
              <h3 className="m-0 text-lg font-black text-white">
                CineBook AI Concierge
              </h3>
              <p className="m-0 text-xs text-slate-400">
                Powered by Groq (openai/gpt-oss-120b) + pgvector Hybrid Semantic Search
              </p>
            </div>
          </div>

          <TabsList className="border border-white/10 bg-black/40 p-1">
            <TabsTrigger
              value="recommend"
              className="rounded-md px-3 py-1.5 text-xs font-bold text-slate-300 data-[state=active]:bg-[#e50914] data-[state=active]:text-white"
            >
              <Film size={13} /> AI Movie Finder
            </TabsTrigger>
            <TabsTrigger
              value="itinerary"
              className="rounded-md px-3 py-1.5 text-xs font-bold text-slate-300 data-[state=active]:bg-emerald-500 data-[state=active]:text-white"
            >
              <Heart size={13} /> Evening Itinerary
            </TabsTrigger>
          </TabsList>
        </div>

        <TabsContents>
          <TabsContent value="recommend">
            <form onSubmit={handleFormSubmit} className="flex flex-wrap gap-2.5 sm:flex-nowrap">
              <div className="relative flex-1">
                <Search
                  size={17}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  type="text"
                  className="form-input pl-11"
                  placeholder="Describe your mood... e.g. 'Mind-bending sci-fi thrillers with stunning visuals'"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>

              <ParticleButton
                type="submit"
                disabled={loading}
                pendingLabel="Thinking..."
                successLabel="Ready"
                onClick={() => handleSearch()}
                className="h-[44px] rounded-xl bg-gradient-to-r from-[#e50914] to-[#c40812] px-5 text-sm font-bold text-white shadow-[0_6px_20px_rgba(229,9,20,0.45)] hover:from-[#f40d1a] hover:to-[#e50914]"
              >
                {loading ? (
                  <>
                    <Loader2 size={15} className="animate-spin" /> Finding...
                  </>
                ) : (
                  <>
                    <Sparkles size={15} /> Ask AI
                  </>
                )}
              </ParticleButton>
            </form>

            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {[
                'Action thrillers with intense fight scenes',
                'Feel good comedy for family weekend',
                'Epic historical dramas like RRR',
              ].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => {
                    setQuery(s);
                    handleSearch(s);
                  }}
                  className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-300 transition hover:border-red-400/50 hover:bg-red-500/10 hover:text-white"
                >
                  ✨ {s}
                </button>
              ))}
            </div>
          </TabsContent>

          <TabsContent value="itinerary">
            <div className="mb-3">
              <div className="mb-2 text-xs text-slate-300">
                Choose a curated mood or plan your own complete dinner + movie + snacks evening:
              </div>
              <div className="flex flex-wrap gap-2">
                {itineraryPresets.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => {
                      setQuery(preset.query);
                      handleSearch(preset.query);
                    }}
                    className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-3 py-2 text-xs font-bold text-emerald-300 transition hover:bg-emerald-500/20"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <form onSubmit={handleFormSubmit} className="flex flex-wrap gap-2.5 sm:flex-nowrap">
              <input
                type="text"
                className="form-input flex-1"
                placeholder="Or describe your plan: e.g., 'Birthday celebration dinner + comedy show in Delhi'"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <ParticleButton
                type="submit"
                disabled={loading}
                onClick={() => handleSearch()}
                className="h-[44px] rounded-xl bg-gradient-to-r from-emerald-500 to-emerald-600 px-5 text-sm font-bold text-white shadow-[0_6px_20px_rgba(16,185,129,0.35)]"
              >
                {loading ? 'Planning...' : '✨ Plan Evening'}
              </ParticleButton>
            </form>
          </TabsContent>
        </TabsContents>
      </Tabs>

      {result && (
        <InkReveal revealKey={result}>
          <div className="mt-4 rounded-xl border border-white/10 bg-black/50 p-4 text-sm leading-relaxed text-slate-200 backdrop-blur-md">
            <div className="mb-1.5 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-red-400">
              <Sparkles size={14} /> AI Concierge Recommendation
            </div>
            <div className="whitespace-pre-wrap">{result}</div>
            {onSelectMovieTitle && (
              <button
                type="button"
                className="mt-3 text-xs font-semibold text-sky-400 underline"
                onClick={() => onSelectMovieTitle(query)}
              >
                Browse matching titles
              </button>
            )}
          </div>
        </InkReveal>
      )}
    </div>
  );
};
