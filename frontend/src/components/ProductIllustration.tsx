interface Props {
  svgKey: string;
  className?: string;
}

export function ProductIllustration({ svgKey, className = "w-14 h-14" }: Props) {
  switch (svgKey) {
    case "headphones":
    case "headphones-pro":
    case "headphones-alt": {
      const accent =
        svgKey === "headphones-pro" ? "#a855f7" : svgKey === "headphones-alt" ? "#f59e0b" : "#3b82f6";
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <path
            d="M16 34v-4a16 16 0 0 1 32 0v4"
            stroke={accent}
            strokeWidth="4"
            strokeLinecap="round"
          />
          <rect x="11" y="31" width="9" height="17" rx="4.5" fill={accent} opacity="0.9" />
          <rect x="44" y="31" width="9" height="17" rx="4.5" fill={accent} opacity="0.9" />
          <path d="M22 46c2 4 6 6 10 6" stroke="#64748b" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );
    }
    case "keyboard":
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <rect x="10" y="20" width="44" height="24" rx="4" stroke="#38bdf8" strokeWidth="2.5" fill="#1e293b" />
          <rect x="14" y="25" width="6" height="4" rx="1" fill="#38bdf8" />
          <rect x="22" y="25" width="6" height="4" rx="1" fill="#94a3b8" />
          <rect x="30" y="25" width="6" height="4" rx="1" fill="#94a3b8" />
          <rect x="38" y="25" width="12" height="4" rx="1" fill="#38bdf8" />
          <rect x="16" y="33" width="32" height="5" rx="1.5" fill="#64748b" />
        </svg>
      );
    case "mouse":
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <rect x="21" y="13" width="22" height="38" rx="11" stroke="#34d399" strokeWidth="2.5" fill="#1e293b" />
          <line x1="32" y1="13" x2="32" y2="28" stroke="#34d399" strokeWidth="2" />
          <rect x="30" y="19" width="4" height="7" rx="2" fill="#34d399" />
        </svg>
      );
    case "monitor":
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <rect x="10" y="14" width="44" height="27" rx="3" stroke="#60a5fa" strokeWidth="2.5" fill="#1e293b" />
          <path d="M26 41l-2 9h16l-2-9" stroke="#60a5fa" strokeWidth="2.5" strokeLinejoin="round" />
          <line x1="20" y1="50" x2="44" y2="50" stroke="#60a5fa" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );
    case "subscription":
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <path
            d="M44 24a14 14 0 0 0-24-4m-4 20a14 14 0 0 0 24 4"
            stroke="#f43f5e"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <polyline points="17 15 19 22 26 20" stroke="#f43f5e" strokeWidth="2.5" strokeLinecap="round" />
          <polyline points="47 49 45 42 38 44" stroke="#f43f5e" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden="true">
          <rect width="64" height="64" rx="14" fill="#0f172a" />
          <path d="M20 26h24v16a6 6 0 0 1-6 6H26a6 6 0 0 1-6-6V26z" stroke="#38bdf8" strokeWidth="2.5" fill="#1e293b" />
          <path d="M26 26v-5a6 6 0 0 1 12 0v5" stroke="#38bdf8" strokeWidth="2.5" />
        </svg>
      );
  }
}
