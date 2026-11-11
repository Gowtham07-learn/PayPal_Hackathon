import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Lock, RefreshCw, ShieldCheck } from "lucide-react";
import { api } from "../services/api";
import type { PurchaseIntent } from "../types/api";
import { useToast } from "../components/ToastContext";
import { Modal } from "../components/Modal";

export function IntentBuilderPage() {
  const { addToast } = useToast();
  const queryClient = useQueryClient();

  const [requestText, setRequestText] = useState("");
  const [useAi, setUseAi] = useState(true);
  const [selectedIntent, setSelectedIntent] = useState<PurchaseIntent | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const [maxTotalDollars, setMaxTotalDollars] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [approvedProductId, setApprovedProductId] = useState("");
  const [approvedSku, setApprovedSku] = useState("");
  const [approvedMerchantId, setApprovedMerchantId] = useState("");
  const [maxQty, setMaxQty] = useState(1);
  const [allowedShippingDollars, setAllowedShippingDollars] = useState("0.00");
  const [allowedTaxDollars, setAllowedTaxDollars] = useState("0.00");
  const [allowedExtraItems, setAllowedExtraItems] = useState(false);
  const [allowSubstitutions, setAllowSubstitutions] = useState(false);
  const [allowSubscriptions, setAllowSubscriptions] = useState(false);

  const { data: products = [] } = useQuery({ queryKey: ["products"], queryFn: () => api.getProducts() });
  const { data: merchants = [] } = useQuery({ queryKey: ["merchants"], queryFn: api.getMerchants });
  const { data: intents = [] } = useQuery({ queryKey: ["intents"], queryFn: api.listIntents });

  const syncFormFromIntent = (intent: PurchaseIntent) => {
    setSelectedIntent(intent);
    setMaxTotalDollars((intent.maximum_total_minor_units / 100).toFixed(2));
    setCurrency(intent.currency);
    setApprovedProductId(intent.approved_product_id || "");
    setApprovedSku(intent.approved_sku || "");
    setApprovedMerchantId(intent.approved_merchant_id || "");
    setMaxQty(intent.maximum_quantity);
    setAllowedShippingDollars((intent.allowed_shipping_minor_units / 100).toFixed(2));
    setAllowedTaxDollars((intent.allowed_tax_minor_units / 100).toFixed(2));
    setAllowedExtraItems(intent.allowed_extra_items);
    setAllowSubstitutions(intent.allow_substitutions);
    setAllowSubscriptions(intent.allow_subscriptions);
  };

  useEffect(() => {
    if (!selectedIntent && intents.length > 0) {
      syncFormFromIntent(intents[0]);
    }
  }, [intents, selectedIntent]);

  const createMutation = useMutation({
    mutationFn: () => api.createIntent({ original_request: requestText, use_ai: useAi }),
    onSuccess: (created) => {
      syncFormFromIntent(created);
      queryClient.invalidateQueries({ queryKey: ["intents"] });
      addToast({ title: "Policy Draft Ready", variant: "info" });
    },
    onError: (err: any) => addToast({ title: "Error", message: err.message, variant: "error" }),
  });

  const updateMutation = useMutation({
    mutationFn: () => {
      if (!selectedIntent) throw new Error("No intent selected");
      return api.updateIntent(selectedIntent.id, {
        approved_product_id: approvedProductId || null,
        approved_sku: approvedSku || null,
        approved_merchant_id: approvedMerchantId || null,
        maximum_total_minor_units: Math.round(parseFloat(maxTotalDollars || "0") * 100),
        currency,
        maximum_quantity: maxQty,
        allowed_shipping_minor_units: Math.round(parseFloat(allowedShippingDollars || "0") * 100),
        allowed_tax_minor_units: Math.round(parseFloat(allowedTaxDollars || "0") * 100),
        allowed_extra_items: allowedExtraItems,
        allow_substitutions: allowSubstitutions,
        allow_subscriptions: allowSubscriptions,
      });
    },
    onSuccess: (updated) => {
      syncFormFromIntent(updated);
      queryClient.invalidateQueries({ queryKey: ["intents"] });
      addToast({ title: `Updated v${updated.version} · Reapproval required`, variant: "info" });
    },
    onError: (err: any) => addToast({ title: "Update failed", message: err.message, variant: "error" }),
  });

  const approveMutation = useMutation({
    mutationFn: () => api.approveIntent(selectedIntent!.id),
    onSuccess: (approved) => {
      syncFormFromIntent(approved);
      setConfirmOpen(false);
      queryClient.invalidateQueries({ queryKey: ["intents"] });
      addToast({ title: `Policy v${approved.version} Signed`, variant: "success" });
    },
    onError: (err: any) => addToast({ title: "Approval failed", message: err.message, variant: "error" }),
  });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-semibold text-white">Customer Intent Builder</h1>
        <p className="text-sm text-[#a1a1a6] mt-1">
          Enter your purchase request, review extracted rules, and cryptographically sign them.
        </p>
      </div>

      {/* Prompt Bar */}
      <div className="rounded-full apple-surface p-2 pl-5 flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
        <input
          type="text"
          value={requestText}
          onChange={(e) => setRequestText(e.target.value)}
          placeholder="e.g. Buy Sony WH-CH720N headphones under $100 from SoundWave Official Audio"
          aria-label="Customer shopping request"
          className="flex-1 bg-transparent text-sm text-white placeholder-[#6e6e73] focus:outline-none py-1.5"
        />
        <label className="inline-flex items-center gap-1.5 text-xs text-[#a1a1a6] px-2 cursor-pointer">
          <input
            type="checkbox"
            checked={useAi}
            onChange={(e) => setUseAi(e.target.checked)}
            className="rounded border-white/20 bg-black text-[#0071e3]"
          />
          AI
        </label>
        <button
          type="button"
          onClick={() => createMutation.mutate()}
          disabled={createMutation.isPending || requestText.trim().length < 5}
          className="inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-40 text-white text-xs font-medium shrink-0 transition"
        >
          {createMutation.isPending && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
          Extract Proposed Policy Draft
        </button>
      </div>

      <div className="grid lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-7">
          {selectedIntent ? (
            <div className="rounded-3xl apple-surface p-6 space-y-6">
              <div className="grid sm:grid-cols-2 gap-4 text-xs">
                <div>
                  <label className="block text-[#a1a1a6] mb-1.5">Product</label>
                  <select
                    value={approvedProductId}
                    onChange={(e) => {
                      const p = products.find((item) => item.id === e.target.value);
                      setApprovedProductId(e.target.value);
                      if (p) {
                        setApprovedSku(p.sku);
                        setApprovedMerchantId(p.merchant_id);
                      }
                    }}
                    className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3.5 py-2.5 text-white"
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} (${p.price_display})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[#a1a1a6] mb-1.5">Merchant</label>
                  <select
                    value={approvedMerchantId}
                    onChange={(e) => setApprovedMerchantId(e.target.value)}
                    className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3.5 py-2.5 text-white"
                  >
                    {merchants.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[#a1a1a6] mb-1.5">Max Total ({currency})</label>
                  <input
                    type="number"
                    step="0.01"
                    value={maxTotalDollars}
                    onChange={(e) => setMaxTotalDollars(e.target.value)}
                    className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3.5 py-2.5 font-mono text-white"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[#a1a1a6] mb-1.5">Currency</label>
                    <select
                      value={currency}
                      onChange={(e) => setCurrency(e.target.value)}
                      className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3.5 py-2.5 font-mono text-white"
                    >
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                      <option value="GBP">GBP</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[#a1a1a6] mb-1.5">Max Qty</label>
                    <input
                      type="number"
                      min={1}
                      max={20}
                      value={maxQty}
                      onChange={(e) => setMaxQty(Number(e.target.value) || 1)}
                      className="w-full rounded-xl bg-black/60 border border-white/[0.1] px-3.5 py-2.5 font-mono text-white"
                    />
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3 text-xs">
                {[
                  { label: "Extra Items", v: allowedExtraItems, set: setAllowedExtraItems },
                  { label: "Substitutions", v: allowSubstitutions, set: setAllowSubstitutions },
                  { label: "Subscriptions", v: allowSubscriptions, set: setAllowSubscriptions },
                ].map((t) => (
                  <label
                    key={t.label}
                    className="flex items-center justify-between rounded-2xl bg-black/40 px-4 py-3 cursor-pointer"
                  >
                    <span className="text-[#f5f5f7]">{t.label}</span>
                    <input
                      type="checkbox"
                      checked={t.v}
                      onChange={(e) => t.set(e.target.checked)}
                      className="rounded border-white/20 bg-black text-[#0071e3]"
                    />
                  </label>
                ))}
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => updateMutation.mutate()}
                  disabled={updateMutation.isPending}
                  className="px-5 py-2.5 rounded-full bg-white/[0.06] hover:bg-white/[0.12] text-xs font-medium text-white"
                >
                  Save Edits
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmOpen(true)}
                  disabled={selectedIntent.status === "APPROVED"}
                  className="inline-flex items-center gap-1.5 px-6 py-2.5 rounded-full bg-[#30d158] hover:bg-[#34db5e] disabled:opacity-50 text-black text-xs font-semibold"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {selectedIntent.status === "APPROVED" ? "Policy Signed" : "Review & Approve Policy"}
                </button>
              </div>
            </div>
          ) : (
            <div className="rounded-3xl apple-surface p-12 text-center space-y-2">
              <Lock className="w-6 h-6 text-[#6e6e73] mx-auto" />
              <div className="text-sm text-[#a1a1a6]">
                Type a purchase instruction above to generate your policy.
              </div>
            </div>
          )}
        </div>

        {/* Wallet-style Policy Pass */}
        <div className="lg:col-span-5">
          <div className="rounded-3xl bg-gradient-to-br from-[#1d1d22] via-[#131317] to-[#0a0a0c] border border-white/[0.12] p-8 shadow-2xl space-y-6">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#a1a1a6] flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-[#2997ff]" />
                IntentGuard Pass
              </span>
              <span
                className={`text-xs font-medium px-3 py-0.5 rounded-full ${
                  selectedIntent?.status === "APPROVED"
                    ? "bg-[#30d158]/20 text-[#30d158]"
                    : "bg-white/[0.08] text-[#a1a1a6]"
                }`}
              >
                {selectedIntent?.status || "NO POLICY"}
              </span>
            </div>

            <div>
              <div className="text-xs text-[#a1a1a6]">Maximum Limit</div>
              <div className="text-5xl font-semibold text-white font-mono mt-1">
                {maxTotalDollars ? `$${maxTotalDollars}` : "—"}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4 pt-4 border-t border-white/[0.08] text-xs font-mono">
              <div>
                <div className="text-[#6e6e73]">SKU</div>
                <div className="text-white mt-0.5">{approvedSku || "—"}</div>
              </div>
              <div>
                <div className="text-[#6e6e73]">Merchant</div>
                <div className="text-white mt-0.5 truncate">{approvedMerchantId || "—"}</div>
              </div>
            </div>

            {selectedIntent?.status === "APPROVED" && (
              <div className="text-xs font-mono text-[#30d158] pt-2">
                Approved &amp; HMAC-Signed · {selectedIntent.policy_hmac?.slice(0, 14)}…
              </div>
            )}
          </div>
        </div>
      </div>

      <Modal open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Sign Purchase Policy">
        <div className="space-y-5">
          <div className="rounded-2xl bg-black/50 p-4 space-y-2 text-xs font-mono">
            <div className="flex justify-between">
              <span className="text-[#a1a1a6]">SKU</span>
              <span className="text-white">{approvedSku}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#a1a1a6]">Max Limit</span>
              <span className="text-[#30d158] font-semibold">
                ${maxTotalDollars} {currency}
              </span>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setConfirmOpen(false)}
              className="px-4 py-2 rounded-full text-xs text-[#a1a1a6]"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => approveMutation.mutate()}
              disabled={approveMutation.isPending}
              className="px-6 py-2 rounded-full bg-[#30d158] text-black text-xs font-semibold"
            >
              Confirm &amp; Sign Policy
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
