import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, ShieldCheck } from "lucide-react";
import { api, formatMinorUnits } from "../services/api";
import { ProductIllustration } from "../components/ProductIllustration";
import { useToast } from "../components/ToastContext";
import { DecisionBadge } from "../components/StatusBadge";

const CATEGORIES = [
  { id: "", label: "All" },
  { id: "headphones", label: "Headphones" },
  { id: "keyboards", label: "Keyboards" },
  { id: "mice", label: "Mice" },
  { id: "monitors", label: "Monitors" },
  { id: "phone_accessories", label: "Accessories" },
  { id: "software_subscriptions", label: "Subscriptions" },
];

export function ShoppingAgentPage() {
  const { addToast } = useToast();
  const [category, setCategory] = useState("");
  const [selectedIntentId, setSelectedIntentId] = useState("");
  const [agentOutput, setAgentOutput] = useState<any>(null);
  const [validationResult, setValidationResult] = useState<any>(null);

  const { data: products = [], isLoading } = useQuery({
    queryKey: ["products", category],
    queryFn: () => api.getProducts(category || undefined),
  });
  const { data: intents = [] } = useQuery({ queryKey: ["intents"], queryFn: api.listIntents });

  const approvedIntents = intents.filter((i) => i.status === "APPROVED");
  const effectiveIntentId = selectedIntentId || approvedIntents[0]?.id || "";

  const runAgentMutation = useMutation({
    mutationFn: () => api.startShoppingAgent(effectiveIntentId, undefined, true),
    onSuccess: (res) => {
      setAgentOutput(res);
      setValidationResult(null);
      addToast({ title: "Cart Proposed", variant: "info" });
    },
    onError: (err: any) => addToast({ title: "Failed", message: err.message, variant: "error" }),
  });

  const validateMutation = useMutation({
    mutationFn: () => api.validateCheckout(effectiveIntentId, agentOutput.cart.id),
    onSuccess: (res) => {
      setValidationResult(res);
      addToast({
        title: res.evaluation.decision,
        variant: res.evaluation.decision === "ALLOW" ? "success" : "error",
      });
    },
    onError: (err: any) => addToast({ title: "Failed", message: err.message, variant: "error" }),
  });

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-white">Storefront</h1>
          <p className="text-sm text-[#a1a1a6] mt-1">Sandbox catalog explored by the AI agent.</p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <button
              key={c.id || "all"}
              type="button"
              onClick={() => setCategory(c.id)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${
                category === c.id ? "bg-white text-black" : "bg-white/[0.06] text-[#a1a1a6] hover:text-white"
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-8">
          {isLoading ? (
            <div className="grid sm:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="h-44 rounded-3xl apple-surface animate-pulse" />
              ))}
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 gap-4">
              {products.map((p) => (
                <article key={p.id} className="rounded-3xl apple-surface p-6 flex flex-col justify-between gap-6">
                  <div className="flex items-start gap-4">
                    <ProductIllustration svgKey={p.image_svg_key} className="w-14 h-14 shrink-0" />
                    <div className="min-w-0">
                      <h3 className="text-base font-semibold text-white leading-snug">{p.title}</h3>
                      <div className="text-xs text-[#a1a1a6] mt-1">{p.merchant_name}</div>
                      <div className="text-[11px] font-mono text-[#6e6e73] mt-1">{p.sku}</div>
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-3 border-t border-white/[0.06]">
                    <span className="font-mono text-lg font-semibold text-white">${p.price_display}</span>
                    {p.is_subscription && (
                      <span className="text-[11px] text-[#ff453a] font-medium">Monthly</span>
                    )}
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>

        {/* Clean Agent Copilot Card */}
        <aside className="lg:col-span-4 rounded-3xl apple-surface p-6 space-y-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Bot className="w-4 h-4 text-[#2997ff]" />
            Agent Copilot
          </div>

          <select
            aria-label="Approved policy"
            value={effectiveIntentId}
            onChange={(e) => setSelectedIntentId(e.target.value)}
            className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3 py-2.5 text-xs text-white"
          >
            {approvedIntents.length === 0 ? (
              <option value="">Approve a policy first</option>
            ) : (
              approvedIntents.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.approved_sku} · ${i.maximum_total_display}
                </option>
              ))
            )}
          </select>

          <button
            type="button"
            disabled={!effectiveIntentId || runAgentMutation.isPending}
            onClick={() => runAgentMutation.mutate()}
            className="w-full py-2.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-50 text-white text-xs font-medium"
          >
            {runAgentMutation.isPending ? "Running..." : "Run Shopping Agent"}
          </button>

          {agentOutput && (
            <div className="space-y-4 pt-3 border-t border-white/[0.08] text-xs">
              <div className="rounded-2xl bg-black/50 p-4 space-y-2 font-mono">
                {agentOutput.cart.items.map((item: any) => (
                  <div key={item.id} className="flex justify-between text-white">
                    <span>{item.sku}</span>
                    <span>{formatMinorUnits(item.line_total_minor_units, agentOutput.cart.currency)}</span>
                  </div>
                ))}
                <div className="flex justify-between pt-2 border-t border-white/[0.08] font-semibold">
                  <span className="text-[#a1a1a6]">Total</span>
                  <span className="text-white">${agentOutput.cart.total_display}</span>
                </div>
              </div>

              <button
                type="button"
                onClick={() => validateMutation.mutate()}
                disabled={validateMutation.isPending}
                className="w-full inline-flex items-center justify-center gap-1.5 py-2.5 rounded-full bg-[#30d158] text-black font-semibold"
              >
                <ShieldCheck className="w-4 h-4" />
                Validate with IntentGuard
              </button>

              {validationResult && (
                <div className="flex justify-center">
                  <DecisionBadge decision={validationResult.evaluation.decision} />
                </div>
              )}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
