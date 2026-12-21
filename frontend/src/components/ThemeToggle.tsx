import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme, type ThemePreference } from "../context/ThemeContext";

const THEME_OPTIONS: ReadonlyArray<{
  value: ThemePreference;
  label: string;
  description: string;
  Icon: typeof Sun;
}> = [
  {
    value: "light",
    label: "Light",
    description: "Bright high-clarity surfaces",
    Icon: Sun,
  },
  {
    value: "dark",
    label: "Dark",
    description: "Low-glare charcoal slate surfaces",
    Icon: Moon,
  },
  {
    value: "system",
    label: "System",
    description: "Follows your OS appearance automatically",
    Icon: Monitor,
  },
];

export function ThemeToggle({ variant = "compact" }: { variant?: "compact" | "full" }) {
  const { theme, resolvedTheme, setTheme } = useTheme();

  if (variant === "full") {
    return (
      <div className="space-y-2.5">
        <div
          role="radiogroup"
          aria-label="Appearance theme"
          className="grid gap-3 sm:grid-cols-3"
        >
          {THEME_OPTIONS.map(({ value, label, description, Icon }) => {
            const selected = theme === value;
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setTheme(value)}
                className={`flex items-start gap-3 rounded-xl border p-3.5 text-left transition ${
                  selected
                    ? "border-brand-600 bg-brand-50 text-brand-950 ring-1 ring-brand-500/30 dark:border-brand-400 dark:bg-brand-950/60 dark:text-brand-100 dark:ring-brand-400/30"
                    : "border-slate-200 bg-white text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-200 dark:hover:bg-slate-800/80"
                }`}
              >
                <span
                  className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                    selected
                      ? "bg-brand-600 text-white dark:bg-brand-400 dark:text-slate-950"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold">{label}</span>
                  <span className="block text-xs text-slate-600 dark:text-slate-400">
                    {description}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
        <p className="text-xs text-slate-600 dark:text-slate-400">
          Selected mode: <strong className="text-slate-900 dark:text-slate-100">{theme}</strong>{" "}
          (currently rendering <strong className="text-slate-900 dark:text-slate-100">{resolvedTheme}</strong> palette).
        </p>
      </div>
    );
  }

  return (
    <div
      role="radiogroup"
      aria-label="Theme mode"
      className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-100/90 p-0.5 dark:border-slate-700 dark:bg-slate-800/90"
    >
      {THEME_OPTIONS.map(({ value, label, Icon }) => {
        const selected = theme === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={selected}
            aria-label={`${label} theme`}
            title={`${label} theme${value === "system" ? ` (${resolvedTheme})` : ""}`}
            onClick={() => setTheme(value)}
            className={`inline-flex min-h-[32px] min-w-[32px] items-center justify-center gap-1 rounded-md px-2 py-1 text-xs font-medium transition ${
              selected
                ? "bg-white text-slate-900 shadow-sm dark:bg-slate-950 dark:text-brand-300"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
            }`}
          >
            <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="hidden xl:inline">{label}</span>
          </button>
        );
      })}
    </div>
  );
}
