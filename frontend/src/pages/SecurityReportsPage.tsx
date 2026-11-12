import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download, FileText, ShieldCheck } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { DecisionBadge } from "../components/StatusBadge";

export function SecurityReportsPage() {
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const { data: analytics } = useQuery({ queryKey: ["analytics"], queryFn: api.getAnalytics });
  const { data: reports = [], isLoading } = useQuery({ queryKey: ["reports"], queryFn: api.listReports });

  const effectiveRunId = selectedRunId || reports[0]?.run_id || null;
  const { data: detail } = useQuery({
    queryKey: ["report-detail", effectiveRunId],
    queryFn: () => api.getReport(effectiveRunId!),
    enabled: Boolean(effectiveRunId),
  });

  return (
    <div className="space-y-8">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-white">Security Telemetry &amp; Reports</h1>
          <p className="text-sm text-[#a1a1a6] mt-1">Recorded execution metrics and PDF evidence.</p>
        </div>
      </div>

      {analytics && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            { label: "Executed Attacks", val: analytics.total_executed_attacks },
            { label: "Blocked by Gate", val: analytics.attacks_blocked },
            { label: "PayPal Leaks", val: analytics.unauthorized_checkouts_reached },
            { label: "Legit Allowed", val: analytics.legitimate_purchases_allowed },
          ].map((k) => (
            <div key={k.label} className="rounded-3xl apple-surface p-6">
              <div className="text-xs text-[#a1a1a6]">{k.label}</div>
              <div className="text-3xl font-semibold text-white font-mono mt-1">{k.val}</div>
            </div>
          ))}
        </div>
      )}

      {analytics && analytics.category_breakdown.length > 0 && (
        <div className="rounded-3xl apple-surface p-6">
          <h2 className="text-sm font-semibold text-white mb-4">Attack outcomes by category</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.category_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="category" stroke="#a1a1a6" fontSize={11} />
                <YAxis stroke="#a1a1a6" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#111114",
                    borderColor: "rgba(255,255,255,0.12)",
                    borderRadius: "12px",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="blocked" name="Blocked" fill="#30d158" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="resisted" name="Resisted" fill="#2997ff" radius={[6, 6, 0, 0]} isAnimationActive={false} />
                <Bar dataKey="leaked" name="Leaked" fill="#ff453a" radius={[6, 6, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 rounded-3xl apple-surface p-5 space-y-3">
          <div className="text-xs font-medium text-[#a1a1a6] px-1">
            Recorded Attack Runs ({reports.length})
          </div>
          {isLoading ? (
            <div className="h-28 rounded-2xl bg-white/[0.03] animate-pulse" />
          ) : reports.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#6e6e73]">No runs recorded yet.</div>
          ) : (
            <div className="space-y-1.5 max-h-96 overflow-y-auto">
              {reports.map((rep) => (
                <button
                  key={rep.run_id}
                  type="button"
                  onClick={() => setSelectedRunId(rep.run_id)}
                  className={`w-full text-left rounded-2xl p-3.5 transition ${
                    effectiveRunId === rep.run_id
                      ? "bg-white/[0.1]"
                      : "bg-black/40 hover:bg-white/[0.05]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-white truncate">{rep.scenario_name}</span>
                    <DecisionBadge decision={rep.decision || rep.status} />
                  </div>
                  <div className="text-[11px] font-mono text-[#6e6e73] mt-1">
                    {rep.scenario_category} · {rep.execution_mode}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7">
          {detail ? (
            <div className="rounded-3xl apple-surface p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-white">{detail.scenario_name}</h2>
                  <div className="text-xs font-mono text-[#a1a1a6] mt-0.5">
                    {detail.paypal_payment_state}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void api.downloadReport(detail.run_id, "json")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-white/[0.06] hover:bg-white/[0.12] text-xs font-medium text-white"
                  >
                    <Download className="w-3.5 h-3.5" />
                    JSON
                  </button>
                  <button
                    type="button"
                    onClick={() => void api.downloadReport(detail.run_id, "pdf")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#0071e3] hover:bg-[#0077ed] text-xs font-medium text-white"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    PDF Report
                  </button>
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-3 text-xs font-mono">
                <div className="rounded-2xl bg-black/50 p-4">
                  <div className="text-[#a1a1a6]">Violations</div>
                  <div className="text-[#ff453a] mt-1">
                    {detail.rule_violations.length ? detail.rule_violations.join(", ") : "None"}
                  </div>
                </div>
                <div className="rounded-2xl bg-black/50 p-4">
                  <div className="text-[#a1a1a6]">Integrity</div>
                  <div className="text-[#30d158] flex items-center gap-1.5 mt-1">
                    <ShieldCheck className="w-4 h-4" />
                    {detail.tamper_chain_valid ? "SHA-256 Chain Verified" : "Mismatch"}
                  </div>
                </div>
              </div>

              <pre className="rounded-2xl bg-black/60 p-4 text-xs font-mono text-[#f5f5f7]/80 whitespace-pre-wrap break-words">
                {detail.untrusted_input}
              </pre>
            </div>
          ) : (
            <div className="rounded-3xl apple-surface p-12 text-center text-xs text-[#6e6e73]">
              Select a run to inspect evidence.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
