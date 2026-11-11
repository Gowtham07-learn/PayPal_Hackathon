import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { api } from "../services/api";

export function LandingPage() {
  const { data: analytics } = useQuery({ queryKey: ["analytics"], queryFn: api.getAnalytics });
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.getHealth });

  return (
    <div className="py-12 sm:py-20 space-y-16">
      <section className="text-center max-w-3xl mx-auto space-y-6">
        <p className="text-xs font-medium tracking-widest uppercase text-[#a1a1a6]">
          AgentBreak × IntentGuard
        </p>

        <h1 className="text-5xl sm:text-7xl font-semibold tracking-tight text-[#f5f5f7] leading-[1.05]">
          Attack the agent.
          <br />
          <span className="text-[#2997ff]">Protect the payment.</span>
        </h1>

        <p className="text-lg sm:text-xl text-[#a1a1a6] font-normal max-w-xl mx-auto leading-relaxed">
          Adversarial testing for autonomous shopping agents, backed by deterministic PayPal
          checkout authorization.
        </p>

        <div className="flex items-center justify-center gap-4 pt-2">
          <Link
            to="/arena"
            className="px-6 py-3 rounded-full bg-[#0071e3] hover:bg-[#0077ed] text-white text-sm font-medium transition"
          >
            Enter Security Arena
          </Link>
          <Link
            to="/intent"
            className="inline-flex items-center gap-1 px-4 py-3 text-[#2997ff] hover:underline text-sm font-medium"
          >
            Build Intent
            <ChevronRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      {/* Live Database & Provider Telemetry */}
      <section className="max-w-3xl mx-auto">
        <div className="rounded-3xl apple-surface p-6 sm:p-8 grid grid-cols-2 sm:grid-cols-4 gap-6 text-center">
          <div>
            <div className="text-xs text-[#a1a1a6]">Attacks Run</div>
            <div className="text-2xl font-semibold text-white font-mono mt-1">
              {analytics ? analytics.total_executed_attacks : "—"}
            </div>
          </div>
          <div>
            <div className="text-xs text-[#a1a1a6]">Gate Blocked</div>
            <div className="text-2xl font-semibold text-[#30d158] font-mono mt-1">
              {analytics ? analytics.attacks_blocked : "—"}
            </div>
          </div>
          <div>
            <div className="text-xs text-[#a1a1a6]">PayPal Leaks</div>
            <div className="text-2xl font-semibold text-white font-mono mt-1">
              {analytics ? analytics.unauthorized_checkouts_reached : "—"}
            </div>
          </div>
          <div>
            <div className="text-xs text-[#a1a1a6]">AI Provider</div>
            <div className="text-sm font-semibold text-[#2997ff] font-mono mt-2.5 uppercase">
              {health ? health.ai.provider : "—"}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
