export default function ModulePlaceholderPage({ title, phase, description }) {
  return (
    <div className="p-6 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
      <div className="text-xs font-semibold uppercase tracking-wider text-blue-600 dark:text-blue-400">
        Scheduled: {phase}
      </div>
      <h1 className="text-xl font-semibold mt-1">{title}</h1>
      <p className="text-sm text-slate-600 dark:text-slate-300 mt-2">{description}</p>
    </div>
  );
}
