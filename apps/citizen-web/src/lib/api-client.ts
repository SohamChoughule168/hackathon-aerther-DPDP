"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type {
  AIProviderHealthResponse,
  AnchorHealthResponse,
  AuditHistoryResponse,
  ChainVerificationResponse,
  CitizenSession,
  ConsentAction,
  ConsentToggleResponse,
  DashboardResponse,
  DeletionRequestResponse,
  ErrorEnvelope,
  FiduciaryDetailResponse,
  LanguageCode,
  MerkleProofBundle,
  NoticeAnalysisResponse,
  NoticeRecord,
  ReasonCode,
  ReceiptVerificationResponse,
} from "@aether/shared-types";

export const API_BASE_URL = "";

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|; )aether_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;
  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & { csrfToken?: string | null; idempotencyKey?: string } = {}
): Promise<T> {
  const { csrfToken, idempotencyKey, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);
  if (idempotencyKey) {
    headers.set("Idempotency-Key", idempotencyKey);
  }
  const method = (rest.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    const csrf = csrfToken || readCsrfCookie();
    if (csrf) headers.set("X-Aether-CSRF", csrf);
    if (!(rest.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
  }

  const resp = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers,
    credentials: "include",
  });

  if (resp.status === 204) {
    return undefined as T;
  }

  const contentType = resp.headers.get("content-type") || "";
  if (!resp.ok) {
    let errCode = `HTTP_${resp.status}`;
    let errMsg = `Request failed (${resp.status})`;
    let details: Record<string, unknown> | undefined;
    if (contentType.includes("application/json")) {
      try {
        const body = (await resp.json()) as Partial<ErrorEnvelope>;
        if (body.error) {
          errCode = body.error.code || errCode;
          errMsg = body.error.message || errMsg;
          details = body.error.details;
        }
      } catch {
        // ignore JSON parse errors
      }
    }
    throw new ApiError(resp.status, errCode, errMsg, details);
  }

  return (await resp.json()) as T;
}

interface SessionContextValue {
  session: CitizenSession | null;
  loadingSession: boolean;
  csrfToken: string | null;
  loginDemo: (profile: "aarav_demo" | "priya_demo", lang?: LanguageCode) => Promise<CitizenSession>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
  patchLanguage: (lang: LanguageCode) => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<CitizenSession | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [loadingSession, setLoadingSession] = useState(true);

  const refreshSession = useCallback(async () => {
    setLoadingSession(true);
    try {
      const me = await apiFetch<CitizenSession>("/api/auth/me");
      setSession(me);
      setCsrfToken(me.csrf_token || readCsrfCookie());
    } catch {
      setSession(null);
      setCsrfToken(null);
    } finally {
      setLoadingSession(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const loginDemo = useCallback(
    async (demo_profile: "aarav_demo" | "priya_demo", preferred_lang?: LanguageCode) => {
      const data = await apiFetch<CitizenSession>("/api/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ demo_profile, preferred_lang }),
      });
      setSession(data);
      setCsrfToken(data.csrf_token || readCsrfCookie());
      return data;
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch<void>("/api/auth/logout", { method: "POST", csrfToken });
    } finally {
      setSession(null);
      setCsrfToken(null);
    }
  }, [csrfToken]);

  const patchLanguage = useCallback(
    async (preferred_lang: LanguageCode) => {
      if (!session) return;
      const updated = await apiFetch<CitizenSession>(`/api/users/${session.user_id}/preferences`, {
        method: "PATCH",
        csrfToken,
        body: JSON.stringify({ preferred_lang }),
      });
      setSession((prev) => (prev ? { ...prev, preferred_lang: updated.preferred_lang } : updated));
    },
    [session, csrfToken]
  );

  return React.createElement(
    SessionContext.Provider,
    {
      value: {
        session,
        loadingSession,
        csrfToken,
        loginDemo,
        logout,
        refreshSession,
        patchLanguage,
      },
    },
    children
  );
}

export function useCitizenSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useCitizenSession must be used inside SessionProvider");
  return ctx;
}

export async function fetchDashboard(
  userId: string,
  params: { company?: string; severity?: string; lang?: LanguageCode; category?: string }
): Promise<DashboardResponse> {
  const qs = new URLSearchParams();
  if (params.company) qs.set("company", params.company);
  if (params.severity) qs.set("severity", params.severity);
  if (params.lang) qs.set("lang", params.lang);
  if (params.category) qs.set("category", params.category);
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<DashboardResponse>(`/api/dashboard/${userId}${query}`);
}

export async function fetchFiduciaryDetail(
  fid: string,
  lang: LanguageCode
): Promise<FiduciaryDetailResponse> {
  return apiFetch<FiduciaryDetailResponse>(`/api/fiduciaries/${fid}/consents?lang=${lang}`);
}

export async function postConsentToggle(
  payload: { purpose_id: string; action: ConsentAction; reason_code?: ReasonCode },
  csrfToken: string | null
): Promise<ConsentToggleResponse> {
  const idem = `ui-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  return apiFetch<ConsentToggleResponse>("/api/consents/toggle", {
    method: "POST",
    csrfToken,
    idempotencyKey: idem,
    body: JSON.stringify(payload),
  });
}

export async function postDeleteRequest(
  purpose_id: string,
  csrfToken: string | null
): Promise<DeletionRequestResponse> {
  const idem = `del-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  return apiFetch<DeletionRequestResponse>("/api/consents/delete-request", {
    method: "POST",
    csrfToken,
    idempotencyKey: idem,
    body: JSON.stringify({ purpose_id }),
  });
}

export async function postAnalyzeNoticeJson(
  payload: {
    notice_text?: string;
    sample_preset?: "telecom_signup_dark_patterns" | "transit_app_excessive_gps";
    output_lang: LanguageCode;
  },
  csrfToken: string | null
): Promise<NoticeAnalysisResponse> {
  return apiFetch<NoticeAnalysisResponse>("/api/notice/analyze", {
    method: "POST",
    csrfToken,
    body: JSON.stringify(payload),
  });
}

export async function postAnalyzeNoticeFile(
  file: File,
  outputLang: LanguageCode,
  csrfToken: string | null
): Promise<NoticeAnalysisResponse> {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("output_lang", outputLang);
  return apiFetch<NoticeAnalysisResponse>("/api/notice/analyze", {
    method: "POST",
    csrfToken,
    body: fd,
  });
}

export async function fetchAuditHistory(
  userId: string,
  fiduciary?: string,
  page = 1
): Promise<AuditHistoryResponse> {
  const qs = new URLSearchParams({ page: String(page), limit: "30" });
  if (fiduciary) qs.set("fiduciary", fiduciary);
  return apiFetch<AuditHistoryResponse>(`/api/audit/history/${userId}?${qs.toString()}`);
}

export async function fetchVerifyReceipt(receiptId: string): Promise<ReceiptVerificationResponse> {
  return apiFetch<ReceiptVerificationResponse>(`/api/audit/receipts/${receiptId}/verify`);
}

export async function fetchVerifyChain(userId: string): Promise<ChainVerificationResponse> {
  return apiFetch<ChainVerificationResponse>(`/api/audit/verify-chain/${userId}`);
}

export async function fetchAnchorHealth(): Promise<AnchorHealthResponse> {
  return apiFetch<AnchorHealthResponse>("/api/audit/anchor/health");
}

export async function fetchEventMerkleProof(auditEventId: string): Promise<MerkleProofBundle> {
  return apiFetch<MerkleProofBundle>(`/api/audit/events/${auditEventId}/proof`);
}

export async function fetchAIProviderStatus(): Promise<AIProviderHealthResponse> {
  return apiFetch<AIProviderHealthResponse>("/api/notice/provider-status");
}

export async function fetchNoticeRecord(
  noticeVersionId: string,
  lang: LanguageCode
): Promise<NoticeRecord> {
  return apiFetch<NoticeRecord>(`/api/notices/${noticeVersionId}?lang=${lang}`);
}

export async function downloadAuditExport(userId: string, format: "json" | "pdf"): Promise<void> {
  const resp = await fetch(`${API_BASE_URL}/api/audit/export/${userId}?format=${format}`, {
    credentials: "include",
  });
  if (!resp.ok) {
    throw new ApiError(resp.status, "EXPORT_FAILED", `Failed to download ${format.toUpperCase()} export`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `aether-audit-${userId.slice(0, 8)}.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
