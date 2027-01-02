"use client";

import React from "react";
import { Activity, KeyRound, RefreshCw, RotateCcw, ShieldAlert } from "lucide-react";

const API_BASE = "";

function getCsrfCookie(): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(/(?:^|; )aether_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

interface AdminSession {
  operator_id: string;
  username: string;
  role: "DPO_VIEWER" | "AUDITOR" | "ADMIN";
  csrf_token?: string;
}

interface HealthData {
  ai_privacy_gate: {
    gemini_tier_mode: string;
    ai_dpa_verified: boolean;
    ocr_pii_masking_enabled: boolean;
  };
  fiduciaries: Array<{
    fiduciary_id: string;
    slug: string;
    name: string;
    dlq_count: number;
    webhook_counts: Record<string, number>;
    keys: Array<{ direction: string; kid: string; status: string }>;
  }>;
}

interface DeliveryItem {
  delivery_id: string;
  correlation_id: string;
  fiduciary_slug: string;
  event_type: string;
  status: string;
  key_id: string;
  attempt_count: number;
  last_error_code: string | null;
  updated_at: string;
}

interface AuditRow {
  audit_event_id: string;
  pseudonymous_user_id: string;
  user_chain_seq: number;
  fiduciary_slug: string;
  action: string;
  webhook_status: string;
  event_hash: string;
  created_at: string;
}

interface AnchorData {
  summary: {
    provider_name: string;
    environment: string;
    region: string;
    require_locked_retention: boolean;
    external_worm_configured: boolean;
    config_valid: boolean;
    validation_error: string | null;
    active_key_id: string;
    signer_trust_level: string;
    latest_checkpoint_seq: number;
    last_anchor_activity_at: string | null;
    pending_count: number;
    failed_count: number;
    verified_external_count: number;
    simulated_count: number;
  };
  deliveries: Array<{
    delivery_id: string;
    checkpoint_seq: number;
    provider_name: string;
    status: string;
    merkle_root: string | null;
    event_count: number;
    key_id: string;
    object_generation: string | null;
    retention_mode: string | null;
    retention_expires_at: string | null;
    attempt_count: number;
    max_attempts: number;
    last_error_code: string | null;
  }>;
}

interface ResilienceData {
  api_status: "ok" | "degraded";
  checked_at: string;
  degraded_reasons: string[];
  database: { dialect: string; reachable: boolean; latency_ms: number };
  redis: { reachable: boolean; mode: string; memory_fallback: boolean; latency_ms: number };
  worker: {
    present: boolean;
    healthy: boolean;
    worker_id?: string | null;
    age_seconds?: number | null;
    status?: string;
  };
  webhooks: {
    pending_total: number;
    dlq_count: number;
    lease_seconds: number;
  };
  simulators: Array<{
    slug: string;
    name: string;
    reachable: boolean;
    circuit_state: string;
    circuit_failures: number;
  }>;
  audit_anchoring: {
    provider_name: string;
    circuit_state?: string;
    pending_count: number;
    failed_count: number;
  };
  ai_provider: {
    status: string;
    circuit_state: string;
    active_provider: string;
  };
  telemetry: {
    api_errors_total: number;
    webhook_deliveries_succeeded: number;
    webhook_deliveries_retried: number;
    webhook_deliveries_dlq: number;
    webhook_lease_recoveries: number;
    anchor_failures: number;
    ai_failures: number;
    recent_failures: Array<{
      timestamp: string;
      subsystem: string;
      target: string;
      error_code: string;
      message: string;
    }>;
  };
}

export default function AdminConsolePage() {
  const [session, setSession] = React.useState<AdminSession | null>(null);
  const [username, setUsername] = React.useState("dpo_admin");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const [health, setHealth] = React.useState<HealthData | null>(null);
  const [resilience, setResilience] = React.useState<ResilienceData | null>(null);
  const [deliveries, setDeliveries] = React.useState<DeliveryItem[]>([]);
  const [auditRows, setAuditRows] = React.useState<AuditRow[]>([]);
  const [anchorData, setAnchorData] = React.useState<AnchorData | null>(null);
  const [rotateKid, setRotateKid] = React.useState("");

  const adminFetch = React.useCallback(
    async <T,>(path: string, init: RequestInit = {}): Promise<T> => {
      const headers = new Headers(init.headers);
      const method = (init.method || "GET").toUpperCase();
      if (method !== "GET") {
        headers.set("Content-Type", "application/json");
        const csrf = session?.csrf_token || getCsrfCookie();
        if (csrf) headers.set("X-Aether-CSRF", csrf);
      }
      const res = await fetch(`${API_BASE}${path}`, {
        ...init,
        headers,
        credentials: "include",
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body?.error?.message || `HTTP ${res.status}`);
      }
      return (await res.json()) as T;
    },
    [session?.csrf_token]
  );

  const refreshAll = React.useCallback(async () => {
    setError(null);
    try {
      const [h, d, a, anc, res] = await Promise.all([
        adminFetch<HealthData>("/api/admin/fiduciaries/health"),
        adminFetch<{ items: DeliveryItem[] }>("/api/admin/webhooks/deliveries"),
        adminFetch<{ items: AuditRow[] }>("/api/admin/audit/events"),
        adminFetch<AnchorData>("/api/admin/audit/anchors"),
        adminFetch<ResilienceData>("/api/admin/system/resilience").catch(() => null),
      ]);
      setHealth(h);
      setDeliveries(d.items);
      setAuditRows(a.items);
      setAnchorData(anc);
      setResilience(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load admin telemetry");
    }
  }, [adminFetch]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await adminFetch<AdminSession>("/api/admin/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setSession(res);
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    }
  };

  React.useEffect(() => {
    if (session) refreshAll();
  }, [session, refreshAll]);

  const handleRetryDlq = async (deliveryId: string) => {
    setError(null);
    try {
      await adminFetch(`/api/admin/webhooks/${deliveryId}/retry`, { method: "POST" });
      setNotice(`Delivery ${deliveryId.slice(0, 8)} re-queued.`);
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Retry failed");
    }
  };

  const handleToggleFault = async (slug: string, force503: boolean) => {
    setError(null);
    try {
      await adminFetch(`/api/admin/simulator/${slug}/faults`, {
        method: "PATCH",
        body: JSON.stringify({ force_503: force503 }),
      });
      setNotice(`Simulator ${slug} force_503=${force503}`);
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Fault toggle failed");
    }
  };

  const handleRotate = async (slug: "reliance" | "best" | "tata") => {
    if (!rotateKid.trim()) return;
    setError(null);
    try {
      await adminFetch("/api/admin/webhooks/keys/rotate", {
        method: "POST",
        body: JSON.stringify({
          fiduciary_slug: slug,
          direction: "OUTBOUND",
          new_kid: rotateKid.trim(),
        }),
      });
      setRotateKid("");
      setNotice(`Rotated OUTBOUND key for ${slug}.`);
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Key rotation failed");
    }
  };

  const handleRevoke = async (kid: string) => {
    setError(null);
    try {
      await adminFetch(`/api/admin/webhooks/keys/${kid}/revoke`, {
        method: "POST",
        body: JSON.stringify({ revocation_reason: "Admin console emergency rotation" }),
      });
      setNotice(`Key ${kid} revoked cleanly.`);
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Revocation failed");
    }
  };

  const handleDemoReset = async () => {
    setError(null);
    try {
      await adminFetch("/api/admin/demo/reset", { method: "POST" });
      setNotice("Demo dataset reset to clean baseline.");
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Demo reset failed");
    }
  };

  const handleRetryAnchor = async (deliveryId: string) => {
    setError(null);
    try {
      await adminFetch(`/api/admin/audit/anchors/${deliveryId}/retry`, { method: "POST" });
      setNotice(`Audit anchor delivery ${deliveryId.slice(0, 8)} re-queued.`);
      await refreshAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Anchor retry failed");
    }
  };

  if (!session) {
    return (
      <section className="mx-auto my-10 max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2 text-[#0F2942]">
          <KeyRound className="h-5 w-5" aria-hidden="true" />
          <h1 className="text-xl font-bold">Operator Sign-In</h1>
        </div>
        <p className="mt-1 text-xs text-slate-600">
          Enter operator username (e.g. dpo_admin, dpo_auditor, dpo_viewer) and configured environment password.
        </p>
        {error ? (
          <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-xs text-red-900">
            {error}
          </p>
        ) : null}
        <form onSubmit={handleLogin} className="mt-4 space-y-3">
          <div>
            <label htmlFor="admin-user" className="block text-xs font-semibold text-slate-700">
              Username
            </label>
            <input
              id="admin-user"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              required
            />
          </div>
          <div>
            <label htmlFor="admin-pass" className="block text-xs font-semibold text-slate-700">
              Password
            </label>
            <input
              id="admin-pass"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              required
            />
          </div>
          <button
            type="submit"
            className="min-h-[42px] w-full cursor-pointer rounded-xl bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#163b5e]"
          >
            Authenticate Operator
          </button>
        </form>
      </section>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">DPO & Simulator Operations</h1>
          <p className="text-xs text-slate-600">
            Signed in as <strong>{session.username}</strong> ({session.role})
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
          {session.role === "ADMIN" ? (
            <button
              type="button"
              onClick={handleDemoReset}
              className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg bg-amber-700 px-3 text-xs font-semibold text-white hover:bg-amber-800"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset Local Demo DB
            </button>
          ) : null}
        </div>
      </div>

      {notice ? (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs font-semibold text-emerald-950">
          {notice}
        </div>
      ) : null}
      {error ? (
        <div role="alert" className="rounded-xl border border-red-300 bg-red-50 p-3 text-xs font-semibold text-red-900">
          {error}
        </div>
      ) : null}

      {/* Phase 5C System Resilience & Dependency Health (Zero PII) */}
      {resilience ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-[#0F2942]">System Resilience & Dependency Health</h2>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                resilience.api_status === "ok"
                  ? "bg-emerald-100 text-emerald-950"
                  : "bg-amber-100 text-amber-950"
              }`}
            >
              {resilience.api_status.toUpperCase()}
            </span>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 text-xs md:grid-cols-5">
            <div className="rounded-lg bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Database</div>
              <div className="mt-0.5 font-bold text-[#0F2942]">
                {resilience.database.dialect} ({resilience.database.reachable ? `${resilience.database.latency_ms}ms` : "DOWN"})
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Redis Security</div>
              <div className="mt-0.5 font-bold text-[#0F2942]">
                {resilience.redis.reachable ? `${resilience.redis.mode} (${resilience.redis.latency_ms}ms)` : "DOWN"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Outbox Worker</div>
              <div className="mt-0.5 font-bold text-[#0F2942]">
                {resilience.worker.present
                  ? `${resilience.worker.status || "active"} (${resilience.worker.age_seconds ?? 0}s ago)`
                  : "inline / idle"}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">Webhook Queue / DLQ</div>
              <div className="mt-0.5 font-bold text-[#0F2942]">
                Pending: {resilience.webhooks.pending_total} · DLQ: {resilience.webhooks.dlq_count}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 p-2.5">
              <div className="font-semibold text-slate-700">AI / Anchor Circuits</div>
              <div className="mt-0.5 font-bold text-[#0F2942]">
                AI: {resilience.ai_provider.circuit_state} · Anchor: {resilience.audit_anchoring.circuit_state || "CLOSED"}
              </div>
            </div>
          </div>
          {resilience.telemetry.recent_failures.length > 0 ? (
            <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-950">
              <strong>Recent Redacted Integration Failures:</strong>{" "}
              {resilience.telemetry.recent_failures
                .slice(0, 3)
                .map((f) => `[${f.subsystem}:${f.target}] ${f.error_code}`)
                .join(" · ")}
            </div>
          ) : null}
        </section>
      ) : null}

      {/* Simulator Health + Keys + Fault Injection */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {(health?.fiduciaries || []).map((f) => (
          <div key={f.fiduciary_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-[#0F2942]">{f.name}</h2>
              <Activity className="h-4 w-4 text-emerald-700" aria-hidden="true" />
            </div>
            <p className="mt-1 text-xs text-slate-600">
              ACK: {f.webhook_counts.ACKNOWLEDGED || 0} · DLQ: {f.dlq_count}
            </p>
            <div className="mt-3 space-y-1.5 text-xs">
              {f.keys.map((k) => (
                <div key={k.kid} className="flex items-center justify-between rounded bg-slate-50 px-2 py-1">
                  <span>
                    {k.direction}: <code>{k.kid}</code> ({k.status})
                  </span>
                  {session.role === "ADMIN" && k.status !== "REVOKED" ? (
                    <button
                      type="button"
                      onClick={() => handleRevoke(k.kid)}
                      className="cursor-pointer font-semibold text-red-700 hover:underline"
                    >
                      Revoke
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
            {session.role === "ADMIN" ? (
              <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => handleToggleFault(f.slug, true)}
                  className="cursor-pointer rounded border border-red-300 bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-red-900"
                >
                  Inject 503
                </button>
                <button
                  type="button"
                  onClick={() => handleToggleFault(f.slug, false)}
                  className="cursor-pointer rounded border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-900"
                >
                  Clear 503
                </button>
              </div>
            ) : null}
          </div>
        ))}
      </section>

      {session.role === "ADMIN" ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <h2 className="flex items-center gap-2 text-sm font-bold text-[#0F2942]">
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            AI Privacy Gate & Outbound Key Rotation
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            AI Tier: <code>{health?.ai_privacy_gate.gemini_tier_mode}</code> · DPA Verified:{" "}
            <code>{String(health?.ai_privacy_gate.ai_dpa_verified)}</code> · OCR Masking:{" "}
            <code>{String(health?.ai_privacy_gate.ocr_pii_masking_enabled)}</code>
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input
              type="text"
              placeholder="New kid (e.g. rel-out-2027-02)"
              value={rotateKid}
              onChange={(e) => setRotateKid(e.target.value)}
              className="min-h-[38px] rounded-lg border border-slate-300 px-3 text-xs"
            />
            <button
              type="button"
              onClick={() => handleRotate("reliance")}
              className="min-h-[38px] cursor-pointer rounded-lg bg-[#0F2942] px-3 text-xs font-semibold text-white"
            >
              Rotate Reliance Outbound Key
            </button>
          </div>
        </section>
      ) : null}

      {/* Webhook Deliveries */}
      <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 className="text-sm font-bold text-[#0F2942]">Webhook Outbox Deliveries</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-600">
                <th className="py-2 pr-3">Fiduciary</th>
                <th className="py-2 pr-3">Event</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Key ID</th>
                <th className="py-2 pr-3">Attempts</th>
                <th className="py-2 pr-3">Error</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {deliveries.map((d) => (
                <tr key={d.delivery_id} className="border-b border-slate-100">
                  <td className="py-2 pr-3 font-semibold">{d.fiduciary_slug}</td>
                  <td className="py-2 pr-3">{d.event_type}</td>
                  <td className="py-2 pr-3 font-semibold">{d.status}</td>
                  <td className="py-2 pr-3"><code>{d.key_id}</code></td>
                  <td className="py-2 pr-3">{d.attempt_count}</td>
                  <td className="py-2 pr-3 text-red-700">{d.last_error_code || "—"}</td>
                  <td className="py-2">
                    {(session.role === "ADMIN" || session.role === "AUDITOR") &&
                    d.status !== "ACKNOWLEDGED" ? (
                      <button
                        type="button"
                        onClick={() => handleRetryDlq(d.delivery_id)}
                        className="cursor-pointer rounded bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white"
                      >
                        Retry
                      </button>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* External Audit Anchor Monitoring (Zero PII) */}
      <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 className="text-sm font-bold text-[#0F2942]">External Audit Anchoring & WORM Checkpoints</h2>
        {anchorData ? (
          <>
            <p className="mt-1 text-xs text-slate-600">
              Provider: <code>{anchorData.summary.provider_name}</code> · Env:{" "}
              <code>{anchorData.summary.environment}</code> · Region:{" "}
              <code>{anchorData.summary.region}</code> · Latest Checkpoint:{" "}
              <strong>#{anchorData.summary.latest_checkpoint_seq}</strong> · Key:{" "}
              <code>{anchorData.summary.active_key_id}</code> ({anchorData.summary.signer_trust_level})
            </p>
            <p className="mt-1 text-xs text-slate-600">
              Verified External: <strong>{anchorData.summary.verified_external_count}</strong> · Pending:{" "}
              <strong>{anchorData.summary.pending_count}</strong> · Failed:{" "}
              <strong>{anchorData.summary.failed_count}</strong> · Simulated:{" "}
              <strong>{anchorData.summary.simulated_count}</strong> · Last Anchor Activity:{" "}
              <code>{anchorData.summary.last_anchor_activity_at || "N/A"}</code>
            </p>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-600">
                    <th className="py-2 pr-3">Seq</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Events</th>
                    <th className="py-2 pr-3">Key ID</th>
                    <th className="py-2 pr-3">Retention</th>
                    <th className="py-2 pr-3">Retries</th>
                    <th className="py-2 pr-3">Error</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {anchorData.deliveries.slice(0, 10).map((d) => (
                    <tr key={d.delivery_id} className="border-b border-slate-100">
                      <td className="py-2 pr-3 font-bold">#{d.checkpoint_seq}</td>
                      <td className="py-2 pr-3 font-semibold">{d.status}</td>
                      <td className="py-2 pr-3">{d.event_count}</td>
                      <td className="py-2 pr-3"><code>{d.key_id}</code></td>
                      <td className="py-2 pr-3">{d.retention_mode || "—"}</td>
                      <td className="py-2 pr-3">{d.attempt_count}/{d.max_attempts}</td>
                      <td className="py-2 pr-3 text-red-700">{d.last_error_code || "—"}</td>
                      <td className="py-2">
                        {(session.role === "ADMIN" || session.role === "AUDITOR") &&
                        (d.status === "ANCHOR_FAILED" || d.status === "ANCHOR_VERIFICATION_FAILED") ? (
                          <button
                            type="button"
                            onClick={() => handleRetryAnchor(d.delivery_id)}
                            className="cursor-pointer rounded bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white"
                          >
                            Retry
                          </button>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </section>

      {/* Read-Only Pseudonymous Audit Log */}
      <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <h2 className="text-sm font-bold text-[#0F2942]">Read-Only Pseudonymous Audit Stream</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-600">
                <th className="py-2 pr-3">Seq</th>
                <th className="py-2 pr-3">Pseudonymous Citizen ID</th>
                <th className="py-2 pr-3">Fiduciary</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Webhook</th>
                <th className="py-2">Event Hash</th>
              </tr>
            </thead>
            <tbody>
              {auditRows.slice(0, 15).map((r) => (
                <tr key={r.audit_event_id} className="border-b border-slate-100">
                  <td className="py-2 pr-3 font-bold">#{r.user_chain_seq}</td>
                  <td className="py-2 pr-3"><code>{r.pseudonymous_user_id.slice(0, 13)}…</code></td>
                  <td className="py-2 pr-3">{r.fiduciary_slug}</td>
                  <td className="py-2 pr-3 font-semibold">{r.action}</td>
                  <td className="py-2 pr-3">{r.webhook_status}</td>
                  <td className="py-2"><code>{r.event_hash.slice(0, 18)}…</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
