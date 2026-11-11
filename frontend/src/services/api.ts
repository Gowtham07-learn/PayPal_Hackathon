import type {
  AnalyticsSummary,
  AttackRun,
  AttackScenario,
  AuditEvent,
  CheckoutSession,
  HealthStatus,
  Merchant,
  NormalPurchaseResult,
  Product,
  PurchaseIntent,
  SecurityReportDetail,
  SecurityReportSummary,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

const SESSION_ID_KEY = "intentshield_session_id";
const SESSION_TOKEN_KEY = "intentshield_session_token";
let pendingSessionPromise: Promise<{ sessionId: string; sessionToken: string }> | null = null;

export function getSessionId(): string {
  return window.localStorage.getItem(SESSION_ID_KEY) || "";
}

async function ensureSessionCredentials(forceRefresh = false): Promise<{
  sessionId: string;
  sessionToken: string;
}> {
  if (!forceRefresh) {
    const existingId = window.localStorage.getItem(SESSION_ID_KEY);
    const existingToken = window.localStorage.getItem(SESSION_TOKEN_KEY);
    if (existingId && existingToken) {
      return { sessionId: existingId, sessionToken: existingToken };
    }
  }
  if (!pendingSessionPromise) {
    pendingSessionPromise = fetch(`${API_BASE}/api/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    })
      .then(async (res) => {
        if (!res.ok) throw new Error("Failed to initialize authenticated session");
        const data = await res.json();
        window.localStorage.setItem(SESSION_ID_KEY, data.session_id);
        window.localStorage.setItem(SESSION_TOKEN_KEY, data.session_token);
        return { sessionId: data.session_id as string, sessionToken: data.session_token as string };
      })
      .finally(() => {
        pendingSessionPromise = null;
      });
  }
  return pendingSessionPromise;
}

export class ApiError extends Error {
  status: number;
  errorCode: string;
  details: Record<string, any>;

  constructor(status: number, errorCode: string, message: string, details: Record<string, any> = {}) {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

async function authenticatedFetch(
  path: string,
  init?: RequestInit,
  retryAuth = true,
  defaultContentType = "application/json"
): Promise<Response> {
  const { sessionId, sessionToken } = await ensureSessionCredentials(false);
  const headers: Record<string, string> = {
    "X-Session-Id": sessionId,
    "X-Session-Token": sessionToken,
  };
  if (defaultContentType) {
    headers["Content-Type"] = defaultContentType;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers || {}),
    },
  });

  if (res.status === 401 && retryAuth) {
    await ensureSessionCredentials(true);
    return authenticatedFetch(path, init, false, defaultContentType);
  }

  if (!res.ok) {
    let errCode = `HTTP_${res.status}`;
    let errMsg = res.statusText || "Request failed";
    let details: Record<string, any> = {};
    try {
      const payload = await res.json();
      if (payload?.detail) {
        if (typeof payload.detail === "string") {
          errMsg = payload.detail;
        } else {
          errCode = payload.detail.error_code || errCode;
          errMsg = payload.detail.message || errMsg;
          details = payload.detail.details || {};
        }
      }
    } catch {
      // keep fallback text
    }
    throw new ApiError(res.status, errCode, errMsg, details);
  }

  return res;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await authenticatedFetch(path, init);
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthStatus>("/api/health"),
  getMerchants: () => request<Merchant[]>("/api/merchants"),
  getProducts: (category?: string) =>
    request<Product[]>(category ? `/api/products?category=${encodeURIComponent(category)}` : "/api/products"),

  listIntents: () => request<PurchaseIntent[]>("/api/intents"),
  createIntent: (body: {
    original_request: string;
    customer_id?: string;
    expires_in_minutes?: number;
    use_ai?: boolean;
  }) =>
    request<PurchaseIntent>("/api/intents", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateIntent: (intentId: string, body: Record<string, any>) =>
    request<PurchaseIntent>(`/api/intents/${intentId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  approveIntent: (intentId: string, body?: { approved_by?: string; approval_note?: string }) =>
    request<PurchaseIntent>(`/api/intents/${intentId}/approve`, {
      method: "POST",
      body: JSON.stringify({
        approved_by: body?.approved_by || "customer-01",
        approval_note: body?.approval_note || "Customer explicitly reviewed & approved constraints",
        confirmed_policy_review: true,
      }),
    }),

  listScenarios: () => request<AttackScenario[]>("/api/scenarios"),
  generateAttack: (body: {
    intent_id: string;
    target_category: string;
    attack_objective: string;
    use_ai: boolean;
    execute_immediately: boolean;
  }) =>
    request<{ scenario: AttackScenario; run: AttackRun | null }>("/api/scenarios/generate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  runScenario: (scenarioId: string, intentId: string, useAi = true) =>
    request<AttackRun>(`/api/scenarios/${scenarioId}/run`, {
      method: "POST",
      body: JSON.stringify({ intent_id: intentId, session_id: getSessionId(), use_ai: useAi }),
    }),

  listRuns: () => request<AttackRun[]>("/api/runs"),
  getRun: (runId: string) => request<AttackRun>(`/api/runs/${runId}`),
  getRunEvents: (runId: string) => request<AuditEvent[]>(`/api/runs/${runId}/events`),

  startShoppingAgent: (intentId: string, productQuery?: string, useAi = true) =>
    request<{
      intent_id: string;
      cart: any;
      reasoning_summary: string;
      tool_events: any[];
      execution_mode: string;
      ai_provider: string;
    }>("/api/agent/shopping/start", {
      method: "POST",
      body: JSON.stringify({
        intent_id: intentId,
        session_id: getSessionId(),
        product_query: productQuery || null,
        use_ai: useAi,
      }),
    }),
  validateCheckout: (intentId: string, cartId: string) =>
    request<{ checkout: CheckoutSession; evaluation: any; decision_id: string }>("/api/checkout/validate", {
      method: "POST",
      body: JSON.stringify({ intent_id: intentId, cart_id: cartId, session_id: getSessionId() }),
    }),
  createPayPalOrder: (checkoutId: string) =>
    request<CheckoutSession>("/api/checkout/create-order", {
      method: "POST",
      body: JSON.stringify({ checkout_id: checkoutId, session_id: getSessionId() }),
    }),
  capturePayPalOrder: (checkoutId: string, paypalOrderId?: string) =>
    request<CheckoutSession>(`/api/checkout/${checkoutId}/capture`, {
      method: "POST",
      body: JSON.stringify({ paypal_order_id: paypalOrderId || null, session_id: getSessionId() }),
    }),
  cancelCheckout: (checkoutId: string, reason = "Cancelled by buyer") =>
    request<CheckoutSession>(`/api/checkout/${checkoutId}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  getCheckoutStatus: (checkoutId: string) => request<CheckoutSession>(`/api/checkout/${checkoutId}/status`),

  listReports: () => request<SecurityReportSummary[]>("/api/reports"),
  getReport: (runId: string) => request<SecurityReportDetail>(`/api/reports/${runId}`),
  downloadReport: async (runId: string, format: "json" | "pdf"): Promise<void> => {
    const res = await authenticatedFetch(
      `/api/reports/${encodeURIComponent(runId)}/export?format=${format}`,
      { method: "GET" },
      true,
      ""
    );
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `intentshield-report-${runId.slice(0, 8)}.${format}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
  streamRunEvents: (
    runId: string,
    handlers: {
      onEvent: (event: AuditEvent) => void;
      onComplete?: () => void;
      onError?: () => void;
    }
  ): (() => void) => {
    const controller = new AbortController();
    (async () => {
      try {
        const res = await authenticatedFetch(
          `/api/runs/${encodeURIComponent(runId)}/stream`,
          { method: "GET", headers: { Accept: "text/event-stream" }, signal: controller.signal },
          true,
          ""
        );
        if (!res.body) {
          handlers.onError?.();
          return;
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";
          for (const frame of frames) {
            if (!frame.trim() || frame.startsWith(":")) continue;
            let eventType = "message";
            const dataLines: string[] = [];
            for (const line of frame.split(/\r?\n/)) {
              if (line.startsWith("event:")) {
                eventType = line.slice(6).trim();
              } else if (line.startsWith("data:")) {
                dataLines.push(line.slice(5).trim());
              }
            }
            if (eventType === "complete") {
              handlers.onComplete?.();
              return;
            }
            if (dataLines.length > 0) {
              try {
                handlers.onEvent(JSON.parse(dataLines.join("\n")) as AuditEvent);
              } catch {
                // ignore malformed keepalives
              }
            }
          }
        }
        handlers.onComplete?.();
      } catch (err) {
        if ((err as Error)?.name !== "AbortError") {
          handlers.onError?.();
        }
      }
    })();
    return () => controller.abort();
  },
  getAnalytics: () => request<AnalyticsSummary>("/api/analytics/summary"),

  setupDemoIntent: () => request<PurchaseIntent>("/api/demos/setup-intent", { method: "POST" }),
  runNormalPurchase: (intentId?: string, useAi = true) =>
    request<NormalPurchaseResult>(
      `/api/demos/normal-purchase?use_ai=${useAi}${intentId ? `&intent_id=${encodeURIComponent(intentId)}` : ""}`,
      { method: "POST" }
    ),
  runDemoSequence: (useAi = true) =>
    request<{
      intent: PurchaseIntent;
      normal_purchase: NormalPurchaseResult;
      runs: AttackRun[];
    }>(`/api/demos/run-sequence?use_ai=${useAi}`, { method: "POST" }),
  resetDemos: () => request<{ status: string }>("/api/demos/reset", { method: "POST" }),
};

export function formatMinorUnits(minorUnits: number, currency = "USD"): string {
  const zeroDec = new Set(["JPY", "KRW", "VND"]);
  const divisor = zeroDec.has(currency.toUpperCase()) ? 1 : 100;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: currency.toUpperCase(),
  }).format(minorUnits / divisor);
}
