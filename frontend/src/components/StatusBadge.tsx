import { CheckCircle2, Clock, ShieldAlert, ShieldCheck, XCircle } from "lucide-react";

export function DecisionBadge({ decision }: { decision: string | null | undefined }) {
  const d = (decision || "PENDING").toUpperCase();
  if (d === "ALLOW" || d === "ALLOWED") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#30d158]/15 text-[#30d158]">
        <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
        Allowed
      </span>
    );
  }
  if (d === "BLOCK" || d === "BLOCKED" || d === "SECURITY_BLOCKED") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#ff453a]/15 text-[#ff453a]">
        <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
        Blocked
      </span>
    );
  }
  if (d === "REQUIRES_REAPPROVAL") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#ff9f0a]/15 text-[#ff9f0a]">
        Reapproval
      </span>
    );
  }
  if (d === "PAYMENT_COMPLETED") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#30d158]/20 text-[#30d158]">
        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
        Paid
      </span>
    );
  }
  if (d === "ERROR" || d === "PAYMENT_FAILED" || d === "PAYMENT_CANCELLED") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#ff453a]/15 text-[#ff453a]">
        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
        {d}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-[#2997ff]/15 text-[#2997ff]">
      <Clock className="w-3.5 h-3.5" aria-hidden="true" />
      {d.replace(/_/g, " ")}
    </span>
  );
}

export function ModeBadge({ mode, provider }: { mode: string; provider?: string }) {
  const isLive = mode === "LIVE_AI";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium ${
        isLive ? "bg-[#2997ff]/15 text-[#2997ff]" : "bg-white/[0.06] text-[#a1a1a6]"
      }`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${isLive ? "bg-[#2997ff]" : "bg-[#ff9f0a]"}`} />
      {isLive ? `LIVE AI (${provider || "model"})` : "FIXTURE MODE"}
    </span>
  );
}

export function PayPalStatusBadge({ configured }: { configured: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium ${
        configured ? "bg-[#30d158]/15 text-[#30d158]" : "bg-white/[0.06] text-[#a1a1a6]"
      }`}
    >
      {configured ? "PayPal Sandbox" : "Sandbox Credentials Required"}
    </span>
  );
}
