import React from 'react';

export default function KpiCard({ title, value, subtitle, icon: Icon, accent = 'cyan' }) {
  const accents = {
    cyan: 'text-sky-400 bg-sky-500/10 border-sky-500/20',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
    rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
    violet: 'text-violet-400 bg-violet-500/10 border-violet-500/20',
  };

  return (
    <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-4 shadow-sm backdrop-blur">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-1.5 text-2xl font-semibold tracking-tight text-slate-50 tabular-nums">
            {value}
          </p>
          {subtitle && <p className="mt-1 text-xs text-slate-400 tabular-nums">{subtitle}</p>}
        </div>
        {Icon && (
          <div className={`rounded-lg border p-2.5 ${accents[accent] || accents.cyan}`}>
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  );
}
