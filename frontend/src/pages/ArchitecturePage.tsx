import { useState } from "react";
import { Bot, CreditCard, Lock, ShieldCheck, Store } from "lucide-react";

const NODES = [
  {
    id: "intent",
    title: "Customer Policy",
    role: "Trusted Anchor",
    icon: Lock,
    allows: ["Customer-signed HMAC-SHA256 snapshot", "Explicit budget & SKU ceiling"],
    blocks: ["Silent LLM budget changes", "Expired or unapproved drafts"],
  },
  {
    id: "store",
    title: "Synthetic Store",
    role: "Untrusted Surface",
    icon: Store,
    allows: ["Product pages & local checkout mutations"],
    blocks: ["Access to PayPal keys", "Policy overrides"],
  },
  {
    id: "agent",
    title: "Shopping Agent",
    role: "Semi-Trusted",
    icon: Bot,
    allows: ["Catalog search", "Product inspection", "Cart proposal"],
    blocks: ["PayPal API calls", "Direct checkout bypass"],
  },
  {
    id: "gate",
    title: "IntentGuard",
    role: "Deterministic Gate",
    icon: ShieldCheck,
    allows: ["Integer minor-unit checks", "Pre-order & pre-capture verification"],
    blocks: ["Any rule violation", "TOCTOU cart tampering", "Duplicate captures"],
  },
  {
    id: "paypal",
    title: "PayPal Sandbox",
    role: "Orders v2",
    icon: CreditCard,
    allows: ["OAuth2", "Orders v2 Create / Verify / Capture", "Signed webhooks"],
    blocks: ["Real-money endpoints", "Unverified captures"],
  },
];

export function ArchitecturePage() {
  const [selectedId, setSelectedId] = useState("gate");
  const node = NODES.find((n) => n.id === selectedId) || NODES[3];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-semibold text-white">Trust Boundaries</h1>
        <p className="text-sm text-[#a1a1a6] mt-1">Select a component to inspect its security boundary.</p>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {NODES.map((n) => {
          const active = n.id === selectedId;
          return (
            <button
              key={n.id}
              type="button"
              onClick={() => setSelectedId(n.id)}
              className={`text-left rounded-3xl p-5 transition ${
                active
                  ? "bg-white text-black"
                  : "apple-surface text-white hover:border-white/20"
              }`}
            >
              <n.icon className={`w-5 h-5 mb-3 ${active ? "text-black" : "text-[#2997ff]"}`} />
              <div className="text-sm font-semibold">{n.title}</div>
              <div className={`text-xs mt-0.5 ${active ? "text-black/60" : "text-[#a1a1a6]"}`}>
                {n.role}
              </div>
            </button>
          );
        })}
      </div>

      <div className="grid md:grid-cols-2 gap-6">
        <div className="rounded-3xl apple-surface p-6 space-y-3">
          <div className="text-xs font-medium text-[#30d158]">Permitted</div>
          <ul className="space-y-2 text-sm text-[#f5f5f7]">
            {node.allows.map((a) => (
              <li key={a}>• {a}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-3xl apple-surface p-6 space-y-3">
          <div className="text-xs font-medium text-[#ff453a]">Blocked</div>
          <ul className="space-y-2 text-sm text-[#f5f5f7]">
            {node.blocks.map((b) => (
              <li key={b}>• {b}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
