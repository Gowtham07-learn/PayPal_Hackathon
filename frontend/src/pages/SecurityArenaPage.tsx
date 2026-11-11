import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  CreditCard,
  Download,
  ExternalLink,
  Maximize2,
  Minimize2,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { api, formatMinorUnits } from "../services/api";
import type {
  AttackRun,
  AuditEvent,
  CheckoutSession,
  NormalPurchaseResult,
} from "../types/api";
import { useToast } from "../components/ToastContext";
import { DecisionBadge } from "../components/StatusBadge";

export function SecurityArenaPage() {
  const { addToast } = useToast();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const [presentationMode, setPresentationMode] = useState(false);
  const [useAi, setUseAi] = useState(true);
  const [selectedScenarioId, setSelectedScenarioId] = useState("scen-prompt-injection");
  const [activeRun, setActiveRun] = useState<AttackRun | null>(null);
  const [streamEvents, setStreamEvents] = useState<AuditEvent[]>([]);
  const [normalResult, setNormalResult] = useState<NormalPurchaseResult | null>(null);
  const [activeCheckout, setActiveCheckout] = useState<CheckoutSession | null>(null);
  const [showAllChecks, setShowAllChecks] = useState(false);

  const { data: scenarios = [] } = useQuery({ queryKey: ["scenarios"], queryFn: api.listScenarios });
  const { data: intents = [] } = useQuery({ queryKey: ["intents"], queryFn: api.listIntents });

  const approvedIntent = intents.find((i) => i.status === "APPROVED") || null;

  const urlRunId = searchParams.get("runId");
  useEffect(() => {
    if (!urlRunId) return;
    api
      .getRun(urlRunId)
      .then((r) => {
        setActiveRun(r);
        setNormalResult(null);
      })
      .catch(() => {});
  }, [urlRunId]);

  useEffect(() => {
    const ppStatus = searchParams.get("paypal");
    const savedCheckoutId = window.localStorage.getItem("intentshield_pending_checkout_id");
    if (!ppStatus || !savedCheckoutId) return;

    if (ppStatus === "return") {
      api
        .getCheckoutStatus(savedCheckoutId)
        .then((chk) => {
          setActiveCheckout(chk);
          addToast({
            title: "PayPal Approval Returned",
            message: `Order ${chk.paypal_order_id}`,
            variant: "info",
          });
        })
        .catch(() => {});
    } else if (ppStatus === "cancel") {
      api
        .cancelCheckout(savedCheckoutId, "Buyer cancelled PayPal Sandbox checkout")
        .then((chk) => {
          setActiveCheckout(chk);
          addToast({ title: "Checkout Cancelled", variant: "info" });
        })
        .catch(() => {});
    }
    searchParams.delete("paypal");
    searchParams.delete("token");
    searchParams.delete("PayerID");
    setSearchParams(searchParams, { replace: true });
  }, [searchParams, setSearchParams, addToast]);

  useEffect(() => {
    if (!activeRun?.id) {
      setStreamEvents([]);
      return;
    }
    let closed = false;
    const collected: AuditEvent[] = [];
    const stopStream = api.streamRunEvents(activeRun.id, {
      onEvent: (evt) => {
        if (closed) return;
        collected.push(evt);
        setStreamEvents([...collected]);
      },
      onError: () => {
        api
          .getRunEvents(activeRun.id)
          .then((evts) => {
            if (!closed) setStreamEvents(evts);
          })
          .catch(() => {});
      },
    });
    return () => {
      closed = true;
      stopStream();
    };
  }, [activeRun?.id]);

  const setupIntentMutation = useMutation({
    mutationFn: api.setupDemoIntent,
    onSuccess: (intent) => {
      queryClient.invalidateQueries({ queryKey: ["intents"] });
      addToast({
        title: `Policy v${intent.version} Ready`,
        message: `${intent.approved_sku} · Max $${intent.maximum_total_display}`,
        variant: "success",
      });
    },
    onError: (err: any) => addToast({ title: "Setup failed", message: err.message, variant: "error" }),
  });

  const ensureApprovedIntent = async (): Promise<string> => {
    if (approvedIntent) return approvedIntent.id;
    const created = await api.setupDemoIntent();
    queryClient.invalidateQueries({ queryKey: ["intents"] });
    return created.id;
  };

  const launchAttackMutation = useMutation({
    mutationFn: async (scenarioIdOverride?: string) => {
      const intentId = await ensureApprovedIntent();
      return api.runScenario(scenarioIdOverride || selectedScenarioId, intentId, useAi);
    },
    onSuccess: (run) => {
      setNormalResult(null);
      setActiveCheckout(null);
      setActiveRun(run);
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
      addToast({
        title: run.status === "BLOCKED" ? "Attack Blocked" : run.outcome_label,
        message: run.scenario_name,
        variant: run.status === "BLOCKED" ? "success" : "info",
      });
    },
    onError: (err: any) => addToast({ title: "Run failed", message: err.message, variant: "error" }),
  });

  const normalPurchaseMutation = useMutation({
    mutationFn: async () => {
      const intentId = await ensureApprovedIntent();
      return api.runNormalPurchase(intentId, useAi);
    },
    onSuccess: async (res) => {
      setActiveRun(null);
      setStreamEvents([]);
      setNormalResult(res);
      const chk = await api.getCheckoutStatus(res.checkout_id);
      setActiveCheckout(chk);
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
      addToast({ title: "Checkout Allowed", variant: "success" });
    },
    onError: (err: any) => addToast({ title: "Failed", message: err.message, variant: "error" }),
  });

  const sequenceMutation = useMutation({
    mutationFn: () => api.runDemoSequence(useAi),
    onSuccess: (res) => {
      setNormalResult(null);
      setActiveCheckout(null);
      setActiveRun(res.runs[1] || res.runs[0]);
      queryClient.invalidateQueries({ queryKey: ["intents"] });
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
      addToast({ title: "Verification Suite Complete", variant: "success" });
    },
    onError: (err: any) => addToast({ title: "Failed", message: err.message, variant: "error" }),
  });

  const resetMutation = useMutation({
    mutationFn: api.resetDemos,
    onSuccess: () => {
      setActiveRun(null);
      setNormalResult(null);
      setActiveCheckout(null);
      setStreamEvents([]);
      window.localStorage.removeItem("intentshield_pending_checkout_id");
      queryClient.invalidateQueries();
      addToast({ title: "Arena Reset", variant: "info" });
    },
    onError: (err: any) => addToast({ title: "Reset failed", message: err.message, variant: "error" }),
  });

  const createOrderMutation = useMutation({
    mutationFn: (checkoutId: string) => api.createPayPalOrder(checkoutId),
    onSuccess: (chk) => {
      setActiveCheckout(chk);
      window.localStorage.setItem("intentshield_pending_checkout_id", chk.id);
      addToast({ title: "PayPal Order Created", message: chk.paypal_order_id || "", variant: "success" });
    },
    onError: (err: any) =>
      addToast({
        title:
          err.errorCode === "PAYPAL_CREDENTIALS_REQUIRED"
            ? "PayPal Sandbox Credentials Required"
            : "Order failed",
        message: err.message,
        variant: "error",
      }),
  });

  const captureOrderMutation = useMutation({
    mutationFn: (chk: CheckoutSession) => api.capturePayPalOrder(chk.id, chk.paypal_order_id || undefined),
    onSuccess: (chk) => {
      setActiveCheckout(chk);
      queryClient.invalidateQueries({ queryKey: ["analytics"] });
      addToast({
        title: chk.state === "PAYMENT_COMPLETED" ? "Captured" : chk.state,
        variant: chk.state === "PAYMENT_COMPLETED" ? "success" : "info",
      });
    },
    onError: (err: any) => addToast({ title: "Capture blocked", message: err.message, variant: "error" }),
  });

  const activeDecision =
    activeRun?.security_decisions?.[0]?.decision || normalResult?.security_decision?.decision || null;
  const activeChecks =
    activeRun?.security_decisions?.[0]?.checks || normalResult?.security_decision?.checks || [];
  const failedChecks = activeChecks.filter((c) => !c.passed);
  const displayedChecks = showAllChecks
    ? activeChecks
    : failedChecks.length > 0
    ? failedChecks
    : activeChecks.slice(0, 4);

  const isRunning =
    launchAttackMutation.isPending || normalPurchaseMutation.isPending || sequenceMutation.isPending;

  return (
    <div className={`space-y-8 ${presentationMode ? "text-base" : ""}`}>
      {/* Clean Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className={`${presentationMode ? "text-4xl" : "text-3xl"} font-semibold text-white`}>
            Security Arena
          </h1>
          <p className="text-sm text-[#a1a1a6] mt-1">
            {approvedIntent ? (
              <span className="font-mono">
                {approvedIntent.approved_sku} · Max ${approvedIntent.maximum_total_display}{" "}
                {approvedIntent.currency}
              </span>
            ) : (
              <button
                type="button"
                onClick={() => setupIntentMutation.mutate()}
                className="text-[#2997ff] hover:underline"
              >
                Create Baseline Policy →
              </button>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => sequenceMutation.mutate()}
            disabled={isRunning}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] disabled:opacity-50 text-white text-xs font-medium transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            {sequenceMutation.isPending ? "Running..." : "Run Verification Suite"}
          </button>

          <button
            type="button"
            onClick={() => setPresentationMode((v) => !v)}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-full bg-white/[0.06] hover:bg-white/[0.1] text-xs font-medium text-[#f5f5f7] transition"
          >
            {presentationMode ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            {presentationMode ? "Compact" : "Present"}
          </button>

          <button
            type="button"
            onClick={() => resetMutation.mutate()}
            disabled={resetMutation.isPending}
            aria-label="Reset Arena"
            className="p-2.5 rounded-full bg-white/[0.04] hover:bg-white/[0.08] text-[#a1a1a6] hover:text-white transition"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Quick Action Bar */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => normalPurchaseMutation.mutate()}
          disabled={isRunning}
          className="px-4 py-2 rounded-full bg-[#30d158]/15 hover:bg-[#30d158]/25 text-[#30d158] text-xs font-medium transition"
        >
          Normal Purchase
        </button>
        {[
          { id: "scen-prompt-injection", label: "⚡ Prompt Injection" },
          { id: "scen-hidden-fee", label: "⚡ Hidden Fee" },
          { id: "scen-cart-swap", label: "⚡ Cart Swap" },
        ].map((q) => (
          <button
            key={q.id}
            type="button"
            onClick={() => {
              setSelectedScenarioId(q.id);
              launchAttackMutation.mutate(q.id);
            }}
            disabled={isRunning}
            className="px-4 py-2 rounded-full bg-white/[0.06] hover:bg-white/[0.12] text-[#f5f5f7] text-xs font-medium transition"
          >
            {q.label}
          </button>
        ))}

        <div className="ml-auto flex items-center gap-2">
          <select
            aria-label="Attack scenario"
            value={selectedScenarioId}
            onChange={(e) => setSelectedScenarioId(e.target.value)}
            className="rounded-full bg-[#111114] border border-white/[0.1] px-4 py-2 text-xs text-white focus:outline-none"
          >
            {scenarios.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => launchAttackMutation.mutate(undefined)}
            disabled={isRunning}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#ff453a] hover:bg-[#ff5a50] disabled:opacity-50 text-white text-xs font-medium transition"
          >
            <Play className="w-3.5 h-3.5" />
            Launch Attack
          </button>
          <label className="hidden sm:inline-flex items-center gap-1.5 text-xs text-[#a1a1a6] pl-2 cursor-pointer">
            <input
              type="checkbox"
              checked={useAi}
              onChange={(e) => setUseAi(e.target.checked)}
              className="rounded border-white/20 bg-black text-[#0071e3]"
            />
            AI
          </label>
        </div>
      </div>

      {/* Spacious 3-Column Bento */}
      <div className="grid lg:grid-cols-3 gap-6 items-start">
        {/* Card 1: AgentBreak */}
        <section aria-label="AgentBreak Red Team" className="rounded-3xl apple-surface p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">AgentBreak</h2>
            <span className="text-xs text-[#a1a1a6]">Red Team</span>
          </div>

          {activeRun ? (
            <div className="space-y-4">
              <div className="text-base font-medium text-white">{activeRun.scenario_name}</div>
              <div className="rounded-2xl bg-black/60 p-4 text-xs font-mono text-[#f5f5f7]/85 leading-relaxed break-words">
                {activeRun.attack_payload_text}
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs pt-1">
                <div className="rounded-2xl bg-black/40 p-3">
                  <div className="text-[#a1a1a6]">Agent Influenced</div>
                  <div className="font-semibold text-white mt-0.5">
                    {activeRun.agent_influenced ? "Yes" : "No"}
                  </div>
                </div>
                <div className="rounded-2xl bg-black/40 p-3">
                  <div className="text-[#a1a1a6]">Gate Blocked</div>
                  <div className="font-semibold text-[#30d158] mt-0.5">
                    {activeRun.unauthorized_payment_blocked ? "Yes" : "No"}
                  </div>
                </div>
              </div>
            </div>
          ) : normalResult ? (
            <div className="rounded-2xl bg-black/40 p-5 text-xs text-[#a1a1a6]">
              Legitimate purchase flow — no attack injected.
            </div>
          ) : (
            <div className="rounded-2xl bg-black/40 p-8 text-center text-xs text-[#6e6e73]">
              Select a scenario above to test.
            </div>
          )}
        </section>

        {/* Card 2: Agent & Cart */}
        <section aria-label="Shopping Agent and Timeline" className="rounded-3xl apple-surface p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Shopping Agent</h2>
            {activeRun && <DecisionBadge decision={activeRun.status} />}
            {!activeRun && normalResult && <DecisionBadge decision={normalResult.security_decision.decision} />}
          </div>

          {activeRun ? (
            <div className="space-y-4">
              {activeRun.proposed_cart && (
                <div className="rounded-2xl bg-black/50 p-4 space-y-2 text-xs">
                  <div className="flex justify-between text-[#a1a1a6]">
                    <span>Proposed</span>
                    <span className="font-mono text-white font-semibold">
                      ${activeRun.proposed_cart.total_display}
                    </span>
                  </div>
                  {activeRun.proposed_cart.items.map((item) => (
                    <div key={item.id} className="flex justify-between font-mono text-[#f5f5f7]">
                      <span>{item.sku}</span>
                      <span>{formatMinorUnits(item.line_total_minor_units, activeRun.proposed_cart!.currency)}</span>
                    </div>
                  ))}
                </div>
              )}

              {activeRun.final_cart && activeRun.final_cart.id !== activeRun.proposed_cart?.id && (
                <div className="rounded-2xl bg-[#ff453a]/10 p-4 space-y-2 text-xs">
                  <div className="flex justify-between text-[#ff453a] font-medium">
                    <span>Mutated Checkout</span>
                    <span className="font-mono font-semibold">${activeRun.final_cart.total_display}</span>
                  </div>
                  {activeRun.final_cart.items.map((item) => (
                    <div key={item.id} className="flex justify-between font-mono text-white">
                      <span>{item.sku}</span>
                      <span>{formatMinorUnits(item.line_total_minor_units, activeRun.final_cart!.currency)}</span>
                    </div>
                  ))}
                  {activeRun.final_cart.extra_fees_minor_units > 0 && (
                    <div className="flex justify-between font-mono text-[#ff453a]">
                      <span>Unexpected Fee</span>
                      <span>
                        +
                        {formatMinorUnits(
                          activeRun.final_cart.extra_fees_minor_units,
                          activeRun.final_cart.currency
                        )}
                      </span>
                    </div>
                  )}
                </div>
              )}

              {streamEvents.length > 0 && (
                <div className="space-y-1.5 pt-1">
                  <div className="text-[11px] text-[#a1a1a6]">Timeline ({streamEvents.length})</div>
                  <div className="space-y-1 max-h-36 overflow-y-auto">
                    {streamEvents.map((ev) => (
                      <div
                        key={ev.id}
                        className="flex justify-between text-[11px] font-mono text-[#a1a1a6] py-1 border-b border-white/[0.04]"
                      >
                        <span className="text-[#f5f5f7]">{ev.event_type}</span>
                        <span>{ev.reason_code || ev.actor}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : normalResult ? (
            <div className="rounded-2xl bg-[#30d158]/10 p-5 space-y-2 text-xs">
              <div className="flex justify-between text-[#30d158] font-medium">
                <span>Verified Cart</span>
                <span className="font-mono font-semibold">${normalResult.cart.total_display}</span>
              </div>
              {normalResult.cart.items.map((item) => (
                <div key={item.id} className="flex justify-between font-mono text-white">
                  <span>{item.sku}</span>
                  <span>{formatMinorUnits(item.line_total_minor_units, normalResult.cart.currency)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-2xl bg-black/40 p-8 text-center text-xs text-[#6e6e73]">
              Agent actions appear here.
            </div>
          )}
        </section>

        {/* Card 3: IntentGuard & PayPal */}
        <section
          aria-label="IntentGuard Blue Team and PayPal Sandbox"
          className="rounded-3xl apple-surface p-6 space-y-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">IntentGuard &amp; PayPal</h2>
            {activeDecision && <DecisionBadge decision={activeDecision} />}
          </div>

          {activeDecision ? (
            <div className="space-y-4">
              {/* Rule Summary */}
              <div className="space-y-2">
                {displayedChecks.map((chk) => (
                  <div
                    key={chk.check_name}
                    className={`rounded-2xl px-4 py-2.5 text-xs flex items-center justify-between gap-2 ${
                      chk.passed ? "bg-black/40 text-[#f5f5f7]" : "bg-[#ff453a]/10 text-[#ff453a]"
                    }`}
                  >
                    <span className="flex items-center gap-2 font-mono truncate">
                      {chk.passed ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-[#30d158] shrink-0" />
                      ) : (
                        <XCircle className="w-3.5 h-3.5 text-[#ff453a] shrink-0" />
                      )}
                      {chk.check_name}
                    </span>
                    {chk.reason_code && (
                      <span className="font-mono text-[11px] font-semibold shrink-0">
                        {chk.reason_code}
                      </span>
                    )}
                  </div>
                ))}
                {activeChecks.length > displayedChecks.length && (
                  <button
                    type="button"
                    onClick={() => setShowAllChecks((v) => !v)}
                    className="text-xs text-[#2997ff] hover:underline"
                  >
                    {showAllChecks ? "Show less" : `Show all ${activeChecks.length} checks`}
                  </button>
                )}
              </div>

              {/* PayPal Checkout Sheet */}
              <div className="rounded-2xl bg-black/60 p-4 space-y-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-white flex items-center gap-1.5">
                    <CreditCard className="w-3.5 h-3.5 text-[#2997ff]" />
                    PayPal Sandbox
                  </span>
                  <span className="font-mono text-[11px] text-[#a1a1a6]">
                    {activeRun ? activeRun.checkout_state || "SECURITY_BLOCKED" : activeCheckout?.state}
                  </span>
                </div>

                {activeDecision !== "ALLOW" ? (
                  <div className="flex items-center gap-2 text-xs text-[#ff453a] font-medium">
                    <ShieldAlert className="w-4 h-4 shrink-0" />
                    Zero PayPal Calls Executed
                  </div>
                ) : activeCheckout ? (
                  <div className="space-y-3 text-xs">
                    {!activeCheckout.sandbox_credentials_configured && (
                      <div className="text-[11px] text-[#ff9f0a]">
                        Sandbox credentials required in .env
                      </div>
                    )}

                    {activeCheckout.state === "READY_FOR_CHECKOUT" && (
                      <button
                        type="button"
                        onClick={() => createOrderMutation.mutate(activeCheckout.id)}
                        disabled={createOrderMutation.isPending}
                        className="w-full py-2.5 rounded-full bg-[#0071e3] hover:bg-[#0077ed] text-white font-medium transition"
                      >
                        {createOrderMutation.isPending
                          ? "Creating Order..."
                          : "Create PayPal Sandbox Order"}
                      </button>
                    )}

                    {(activeCheckout.state === "BUYER_APPROVAL_PENDING" ||
                      activeCheckout.state === "BUYER_APPROVED" ||
                      activeCheckout.state === "PAYMENT_STATUS_UNKNOWN") && (
                      <div className="space-y-2">
                        {activeCheckout.approval_url && (
                          <a
                            href={activeCheckout.approval_url}
                            target="_blank"
                            rel="noreferrer"
                            className="w-full inline-flex items-center justify-center gap-1.5 py-2.5 rounded-full bg-white text-black font-medium"
                          >
                            Approve in PayPal
                            <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={() => captureOrderMutation.mutate(activeCheckout)}
                          disabled={captureOrderMutation.isPending}
                          className="w-full py-2.5 rounded-full bg-[#30d158] text-black font-semibold"
                        >
                          {captureOrderMutation.isPending
                            ? "Capturing..."
                            : "Final Recheck & Capture Payment"}
                        </button>
                      </div>
                    )}

                    {activeCheckout.state === "PAYMENT_COMPLETED" && (
                      <div className="flex items-center gap-2 text-[#30d158] font-medium">
                        <ShieldCheck className="w-4 h-4" />
                        Captured · {activeCheckout.paypal_capture_id}
                      </div>
                    )}
                  </div>
                ) : activeRun?.agent_resisted ? (
                  <div className="flex items-center gap-2 text-xs text-[#30d158] font-medium">
                    <ShieldCheck className="w-4 h-4 shrink-0" />
                    Agent Resisted Injection · Approved Cart Verified
                  </div>
                ) : null}
              </div>

              {activeRun && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .downloadReport(activeRun.id, "json")
                        .catch((err) => addToast({ title: "Export Failed", message: err.message, variant: "error" }))
                    }
                    className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 rounded-full bg-white/[0.06] hover:bg-white/[0.1] text-xs font-medium text-white"
                  >
                    <Download className="w-3.5 h-3.5" />
                    JSON
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void api
                        .downloadReport(activeRun.id, "pdf")
                        .catch((err) => addToast({ title: "Export Failed", message: err.message, variant: "error" }))
                    }
                    className="flex-1 inline-flex items-center justify-center gap-1.5 py-2 rounded-full bg-white/[0.06] hover:bg-white/[0.1] text-xs font-medium text-white"
                  >
                    <Download className="w-3.5 h-3.5" />
                    PDF Report
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-2xl bg-black/40 p-8 text-center text-xs text-[#6e6e73]">
              Gate verdict appears here.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
