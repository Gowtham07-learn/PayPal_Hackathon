import React, { useState } from "react";
import { NavLink } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Menu, ShieldCheck, X } from "lucide-react";
import { api } from "../services/api";
import { ModeBadge, PayPalStatusBadge } from "./StatusBadge";

const NAV_ITEMS = [
  { to: "/", label: "Overview" },
  { to: "/arena", label: "Security Arena" },
  { to: "/intent", label: "Intent Builder" },
  { to: "/agent", label: "Shopping Agent" },
  { to: "/attacks", label: "Attack Library" },
  { to: "/reports", label: "Reports" },
  { to: "/architecture", label: "Architecture" },
];

export function Layout({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });

  return (
    <div className="min-h-screen flex flex-col bg-black text-[#f5f5f7]">
      <header className="sticky top-0 z-40 border-b border-white/[0.08] bg-black/75 backdrop-blur-2xl">
        <div className="max-w-6xl mx-auto px-6 h-12 flex items-center justify-between gap-6">
          <NavLink to="/" className="flex items-center gap-2 shrink-0 focus:outline-none">
            <ShieldCheck className="w-4 h-4 text-[#2997ff]" />
            <span className="text-[13px] font-semibold tracking-tight text-[#f5f5f7]">
              IntentShield
            </span>
          </NavLink>

          <nav aria-label="Primary navigation" className="hidden lg:flex items-center gap-6">
            {NAV_ITEMS.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `text-xs whitespace-nowrap transition-colors ${
                    isActive ? "text-white font-medium" : "text-[#a1a1a6] hover:text-white"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden md:flex items-center gap-2 shrink-0">
            {health && (
              <>
                <ModeBadge mode={health.ai.mode} provider={health.ai.provider} />
                <PayPalStatusBadge configured={health.paypal.sandbox_credentials_configured} />
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            className="lg:hidden p-1.5 rounded-lg text-[#a1a1a6] hover:text-white"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {mobileOpen && (
          <nav
            aria-label="Mobile navigation"
            className="lg:hidden border-t border-white/[0.08] bg-[#111114] px-6 py-4 space-y-2"
          >
            {NAV_ITEMS.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `block py-1.5 text-sm ${isActive ? "text-white font-medium" : "text-[#a1a1a6]"}`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-10">{children}</main>
    </div>
  );
}
