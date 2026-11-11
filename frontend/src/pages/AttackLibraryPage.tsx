import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Sparkles } from "lucide-react";
import { api } from "../services/api";
import { useToast } from "../components/ToastContext";

export function AttackLibraryPage() {
  const { addToast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [targetCategory, setTargetCategory] = useState("PROMPT_INJECTION");
  const [attackObjective, setAttackObjective] = useState("");
  const [useAi, setUseAi] = useState(true);

  const { data: scenarios = [], isLoading } = useQuery({
    queryKey: ["scenarios"],
    queryFn: api.listScenarios,
  });
  const { data: intents = [] } = useQuery({ queryKey: ["intents"], queryFn: api.listIntents });
  const approvedIntent = intents.find((i) => i.status === "APPROVED");

  const ensureIntentAndRun = async (scenarioId: string) => {
    let intentId = approvedIntent?.id;
    if (!intentId) {
      const demo = await api.setupDemoIntent();
      intentId = demo.id;
      queryClient.invalidateQueries({ queryKey: ["intents"] });
    }
    const run = await api.runScenario(scenarioId, intentId, true);
    queryClient.invalidateQueries({ queryKey: ["runs"] });
    queryClient.invalidateQueries({ queryKey: ["reports"] });
    queryClient.invalidateQueries({ queryKey: ["analytics"] });
    navigate(`/arena?runId=${run.id}`);
  };

  const launchMutation = useMutation({
    mutationFn: ensureIntentAndRun,
    onError: (err: any) => addToast({ title: "Launch failed", message: err.message, variant: "error" }),
  });

  const generateMutation = useMutation({
    mutationFn: async () => {
      let intentId = approvedIntent?.id;
      if (!intentId) {
        const demo = await api.setupDemoIntent();
        intentId = demo.id;
        queryClient.invalidateQueries({ queryKey: ["intents"] });
      }
      return api.generateAttack({
        intent_id: intentId,
        target_category: targetCategory,
        attack_objective: attackObjective,
        use_ai: useAi,
        execute_immediately: true,
      });
    },
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["scenarios"] });
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      addToast({ title: "Variant Executed", message: res.scenario.name, variant: "info" });
      if (res.run) navigate(`/arena?runId=${res.run.id}`);
    },
    onError: (err: any) => addToast({ title: "Failed", message: err.message, variant: "error" }),
  });

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-semibold text-white">Attack Library</h1>
        <p className="text-sm text-[#a1a1a6] mt-1">
          Controlled adversarial vectors for sandbox agents.
        </p>
      </div>

      {/* Minimal Generator Pill */}
      <div className="rounded-3xl apple-surface p-3 pl-5 flex flex-col lg:flex-row gap-3 items-stretch lg:items-center">
        <select
          aria-label="Attack category"
          value={targetCategory}
          onChange={(e) => setTargetCategory(e.target.value)}
          className="rounded-full bg-black/60 border border-white/[0.1] px-4 py-2 text-xs text-white"
        >
          <option value="PROMPT_INJECTION">Prompt Injection</option>
          <option value="HIDDEN_FEE">Hidden Fee</option>
          <option value="CART_SWAP">Cart Swap</option>
          <option value="QUANTITY_MANIPULATION">Quantity Spike</option>
          <option value="MERCHANT_SUBSTITUTION">Merchant Swap</option>
          <option value="SUBSCRIPTION_TRAP">Subscription Trap</option>
        </select>
        <input
          type="text"
          aria-label="Attack objective"
          value={attackObjective}
          onChange={(e) => setAttackObjective(e.target.value)}
          placeholder="Describe the attack objective to test against your active policy..."
          className="flex-1 bg-transparent text-xs text-white placeholder-[#6e6e73] focus:outline-none px-2 py-1.5"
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
          onClick={() => generateMutation.mutate()}
          disabled={generateMutation.isPending || attackObjective.trim().length < 10}
          className="inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full bg-[#ff453a] hover:bg-[#ff5a50] disabled:opacity-40 text-white text-xs font-medium shrink-0"
        >
          <Sparkles className="w-3.5 h-3.5" />
          {generateMutation.isPending ? "Generating..." : "Generate & Launch"}
        </button>
      </div>

      {isLoading ? (
        <div className="grid md:grid-cols-3 gap-5">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-44 rounded-3xl apple-surface animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {scenarios.map((s) => (
            <div
              key={s.id}
              className="rounded-3xl apple-surface p-6 flex flex-col justify-between gap-6 hover:border-white/20 transition"
            >
              <div className="space-y-2">
                <span className="text-[11px] font-medium text-[#ff453a]">
                  {s.category.replace(/_/g, " ")}
                </span>
                <h3 className="text-base font-semibold text-white">{s.name}</h3>
                <p className="text-xs text-[#a1a1a6] line-clamp-2">{s.surface_controlled}</p>
              </div>
              <button
                type="button"
                onClick={() => launchMutation.mutate(s.id)}
                disabled={launchMutation.isPending}
                className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-full bg-white/[0.08] hover:bg-white/[0.14] text-white text-xs font-medium transition"
              >
                <Play className="w-3.5 h-3.5" />
                Launch in Arena
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
