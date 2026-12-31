"use client";

import React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as Dialog from "@radix-ui/react-dialog";
import { ArrowLeft, CheckCircle2, FileText, Lock, RefreshCw, Scale, Trash2, X } from "lucide-react";
import type {
  ConsentAction,
  FiduciaryDetailResponse,
  PurposeItem,
  ReasonCode,
} from "@aether/shared-types";
import { DemoLoginGate } from "@/components/AppShell";
import { DataFlowDiagram } from "@/components/DataFlowDiagram";
import { NoticeViewerModal } from "@/components/NoticeViewerModal";
import { ClassificationBadge, LegalGroundBadge, SimulatorBadge } from "@/components/StatusBadge";
import {
  ApiError,
  fetchFiduciaryDetail,
  postConsentToggle,
  postDeleteRequest,
  useCitizenSession,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

export default function CompanyDetailPage() {
  const params = useParams<{ fid: string }>();
  const fidSlug = params?.fid || "reliance";
  const { session, loadingSession, csrfToken } = useCitizenSession();
  const { lang, t, formatIstDate } = useI18n();

  const [detail, setDetail] = React.useState<FiduciaryDetailResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [liveMsg, setLiveMsg] = React.useState<string | null>(null);

  const [modalAction, setModalAction] = React.useState<{
    purpose: PurposeItem;
    action: ConsentAction;
  } | null>(null);
  const [reasonCode, setReasonCode] = React.useState<ReasonCode | "">("");
  const [deletePurpose, setDeletePurpose] = React.useState<PurposeItem | null>(null);
  const [noticeModalId, setNoticeModalId] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const loadDetail = React.useCallback(async (clearError = false) => {
    if (!session) return;
    setLoading(true);
    if (clearError) setError(null);
    try {
      const data = await fetchFiduciaryDetail(fidSlug, lang);
      setDetail(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load fiduciary");
    } finally {
      setLoading(false);
    }
  }, [session, fidSlug, lang]);

  React.useEffect(() => {
    loadDetail(true);
  }, [loadDetail]);

  const pollUntilSettled = React.useCallback(async () => {
    for (let i = 0; i < 20; i++) {
      await new Promise((r) => setTimeout(r, 400));
      try {
        const fresh = await fetchFiduciaryDetail(fidSlug, lang);
        setDetail(fresh);
        const stillPending = fresh.purposes.some(
          (p) => p.last_webhook_status === "PENDING" || p.last_webhook_status === "DISPATCHED"
        );
        if (!stillPending) break;
      } catch {
        break;
      }
    }
  }, [fidSlug, lang]);

  React.useEffect(() => {
    if (!detail) return;
    const anyInFlight = detail.purposes.some(
      (p) => p.last_webhook_status === "PENDING" || p.last_webhook_status === "DISPATCHED"
    );
    if (!anyInFlight) return;
    const timer = setTimeout(() => {
      loadDetail();
    }, 500);
    return () => clearTimeout(timer);
  }, [detail, loadDetail]);

  const handleConfirmToggle = async () => {
    if (!modalAction) return;
    setBusy(true);
    setError(null);
    try {
      const res = await postConsentToggle(
        {
          purpose_id: modalAction.purpose.purpose_id,
          action: modalAction.action,
          reason_code: reasonCode || undefined,
        },
        csrfToken
      );
      setModalAction(null);
      setReasonCode("");
      setLiveMsg(
        `${t.screen2.pollProgress} · Updated Exposure Index: ${res.updated_privacy_exposure_index}/100`
      );
      await loadDetail();
      await pollUntilSettled();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.code}: ${e.message}` : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletePurpose) return;
    setBusy(true);
    setError(null);
    try {
      await postDeleteRequest(deletePurpose.purpose_id, csrfToken);
      setDeletePurpose(null);
      setLiveMsg("Simulated deletion request queued. Verifying acknowledgement...");
      await loadDetail();
      await pollUntilSettled();
    } catch (e) {
      setError(e instanceof ApiError ? `${e.code}: ${e.message}` : String(e));
      setDeletePurpose(null);
      await loadDetail(false);
    } finally {
      setBusy(false);
    }
  };

  if (loadingSession) return <p className="py-10 text-center text-sm">{t.common.loading}</p>;
  if (!session) return <DemoLoginGate />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          {t.screen2.backToFootprint}
        </Link>

        <div role="navigation" aria-label="Switch company" className="flex gap-2">
          {[
            { slug: "reliance", label: "Reliance" },
            { slug: "best", label: "BEST" },
            { slug: "tata", label: "Tata" },
          ].map((c) => (
            <Link
              key={c.slug}
              href={`/fiduciaries/${c.slug}`}
              className={`min-h-[38px] rounded-lg px-3 py-2 text-xs font-semibold ${
                fidSlug === c.slug
                  ? "bg-[#0F2942] text-white"
                  : "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
              }`}
            >
              {c.label}
            </Link>
          ))}
        </div>
      </div>

      {detail ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <SimulatorBadge label={t.screen1.card.simulatorBadge} />
                <span className="text-xs font-semibold text-slate-600">{detail.fiduciary.category}</span>
              </div>
              <h1 className="mt-2 text-2xl font-bold text-[#0F2942]">{detail.fiduciary.name}</h1>
            </div>
            <button
              type="button"
              onClick={() => loadDetail(true)}
              className="inline-flex min-h-[40px] cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 text-xs font-semibold text-slate-800 hover:bg-slate-100"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh Status
            </button>
          </div>
        </div>
      ) : null}

      {liveMsg ? (
        <div role="status" aria-live="polite" className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-sm font-medium text-emerald-950">
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{liveMsg}</span>
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          data-testid="company-error-alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-900"
        >
          {t.common.errorPrefix} {error}
        </div>
      ) : null}

      {detail?.data_flow_graph ? (
        <DataFlowDiagram
          nodes={detail.data_flow_graph.nodes}
          edges={detail.data_flow_graph.edges}
        />
      ) : null}

      <section aria-labelledby="purposes-heading" className="space-y-4">
        <h2 id="purposes-heading" className="text-lg font-bold text-[#0F2942]">
          {t.screen2.purposesHeading}
        </h2>

        {loading && !detail ? <p className="text-sm text-slate-600">{t.common.loading}</p> : null}

        {(detail?.purposes || []).map((purpose) => {
          const isHold =
            purpose.retention_constraint === "STATUTORY_RETENTION_HOLD" ||
            purpose.retention_status === "FIDUCIARY_LEGAL_HOLD";
          const isSec7a =
            purpose.processing_basis === "LEGITIMATE_USE" &&
            purpose.legitimate_use_subground === "SEC_7A_VOLUNTARY";
          const isConsent = purpose.processing_basis === "CONSENT";

          return (
            <article
              key={purpose.purpose_id}
              data-testid={`purpose-card-${purpose.purpose_code}`}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    {purpose.ui_classifications.map((cls) => (
                      <ClassificationBadge
                        key={cls}
                        category={cls}
                        severity={purpose.risk_severity}
                      />
                    ))}
                    <LegalGroundBadge
                      basis={purpose.processing_basis}
                      subground={purpose.legitimate_use_subground}
                    />
                  </div>
                  <h3 className="mt-2.5 text-lg font-bold text-[#0F2942]">
                    {purpose.localized_summary.title}
                  </h3>
                  <p className="text-xs text-slate-600">Data Scope: {purpose.data_type}</p>
                </div>

                {purpose.notice_version_id ? (
                  <button
                    type="button"
                    onClick={() => setNoticeModalId(purpose.notice_version_id)}
                    className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                    {t.screen2.viewNoticeBtn}
                  </button>
                ) : null}
              </div>

              {/* 3 plain-language bullets */}
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-800">
                {purpose.localized_summary.bullets.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>

              <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700">
                <strong>Effect:</strong> {purpose.localized_summary.withdrawal_consequence}
              </p>

              {/* Legal Hold details if applicable */}
              {isHold && purpose.legal_hold_reason ? (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                  <Scale className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div>
                    <div className="font-bold">Legal Retention Hold Notice</div>
                    <p>{purpose.legal_hold_reason}</p>
                    {purpose.legal_hold_basis ? (
                      <p className="mt-0.5 font-medium">
                        Legal Basis: {purpose.legal_hold_basis} · Expires:{" "}
                        {formatIstDate(purpose.legal_hold_expires_at)}
                      </p>
                    ) : null}
                  </div>
                </div>
              ) : null}

              {/* Orthogonal 5-State Telemetry Strip */}
              <dl className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-5">
                <div>
                  <dt className="text-slate-600">{t.screen2.states.consent}</dt>
                  <dd className="font-bold text-slate-900">{purpose.consent_status}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">{t.screen2.states.processing}</dt>
                  <dd className="font-bold text-slate-900">{purpose.processing_status}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">{t.screen2.states.deletion}</dt>
                  <dd className="font-bold text-slate-900">{purpose.deletion_status}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">{t.screen2.states.retention}</dt>
                  <dd className="font-bold text-slate-900">{purpose.retention_status}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">{t.screen2.states.webhook}</dt>
                  <dd className="font-bold text-slate-900">
                    {purpose.last_webhook_status}
                    {purpose.last_simulator_tx_ref ? ` (${purpose.last_simulator_tx_ref})` : ""}
                  </dd>
                </div>
              </dl>

              {/* Citizen Action Controls */}
              <div className="mt-4 flex flex-wrap items-center gap-2.5">
                {isConsent && purpose.consent_status === "GRANTED" ? (
                  <button
                    type="button"
                    onClick={() => setModalAction({ purpose, action: "WITHDRAW" })}
                    className="min-h-[44px] cursor-pointer rounded-xl bg-[#B42318] px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-800"
                  >
                    {t.screen2.withdrawBtn}
                  </button>
                ) : null}

                {isConsent && purpose.consent_status === "NOT_GRANTED" ? (
                  <>
                    <button
                      type="button"
                      onClick={() => setModalAction({ purpose, action: "GRANT" })}
                      className="min-h-[44px] cursor-pointer rounded-xl bg-[#0F2942] px-4 py-2 text-sm font-semibold text-white hover:bg-[#163b5e]"
                    >
                      {t.screen2.grantBtn}
                    </button>
                    <button
                      type="button"
                      onClick={() => setModalAction({ purpose, action: "DENY" })}
                      className="min-h-[44px] cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-900 hover:bg-slate-50"
                    >
                      {t.screen2.denyBtn}
                    </button>
                  </>
                ) : null}

                {isConsent &&
                (purpose.consent_status === "WITHDRAWN" ||
                  purpose.consent_status === "CONSENT_DENIED") ? (
                  <button
                    type="button"
                    onClick={() => setModalAction({ purpose, action: "GRANT" })}
                    className="min-h-[44px] cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-900 hover:bg-slate-50"
                  >
                    {t.screen2.grantBtn}
                  </button>
                ) : null}

                {isSec7a && purpose.consent_status === "GRANTED" ? (
                  <button
                    type="button"
                    onClick={() => setModalAction({ purpose, action: "INDICATE_NON_CONSENT" })}
                    className="min-h-[44px] cursor-pointer rounded-xl bg-amber-800 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-900"
                  >
                    {t.screen2.sec7aBtn}
                  </button>
                ) : null}

                {/* Separate Deletion Control */}
                {isHold ? (
                  <button
                    type="button"
                    onClick={() => setDeletePurpose(purpose)}
                    className="inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 rounded-xl border border-amber-400 bg-amber-50 px-4 py-2 text-xs font-semibold text-amber-950 hover:bg-amber-100"
                  >
                    <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                    {t.screen2.legalHoldBlocked}
                  </button>
                ) : null}

                {!isHold &&
                (purpose.consent_status === "WITHDRAWN" ||
                  purpose.consent_status === "NON_CONSENT_INDICATED") &&
                purpose.deletion_status !== "SIMULATED_DELETED" ? (
                  <button
                    type="button"
                    onClick={() => setDeletePurpose(purpose)}
                    className="inline-flex min-h-[44px] cursor-pointer items-center gap-1.5 rounded-xl border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-900 hover:bg-red-50"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                    {t.screen2.deleteBtn}
                  </button>
                ) : null}
              </div>
            </article>
          );
        })}
      </section>

      {/* Withdrawal / Grant / Sec 7(a) Confirmation Dialog */}
      <Dialog.Root open={modalAction !== null} onOpenChange={(o) => !o && setModalAction(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <Dialog.Title className="text-lg font-bold text-slate-900">
                {modalAction?.action === "INDICATE_NON_CONSENT"
                  ? t.screen2.confirmSec7aTitle
                  : modalAction?.action === "GRANT"
                    ? t.screen2.grantBtn
                    : t.screen2.confirmWithdrawTitle}
              </Dialog.Title>
              <Dialog.Close
                aria-label={t.common.close}
                className="inline-flex min-h-[36px] min-w-[36px] cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-700"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Dialog.Close>
            </div>
            <Dialog.Description className="mt-2 text-sm text-slate-700">
              {modalAction?.action === "INDICATE_NON_CONSENT"
                ? t.screen2.confirmSec7aBody
                : t.screen2.confirmWithdrawBody}
            </Dialog.Description>

            <div className="mt-4">
              <label htmlFor="reason-code-select" className="block text-xs font-semibold text-slate-700">
                {t.screen2.reasonLabel}
              </label>
              <select
                id="reason-code-select"
                value={reasonCode}
                onChange={(e) => setReasonCode(e.target.value as ReasonCode | "")}
                className="mt-1 min-h-[42px] w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
              >
                <option value="">-- Optional --</option>
                <option value="NO_LONGER_NEEDED">No longer needed</option>
                <option value="PRIVACY_CONCERN">Privacy concern</option>
                <option value="EXCESSIVE_PROFILING">Excessive profiling / ads</option>
                <option value="PREFER_ALTERNATIVE">Prefer another service</option>
                <option value="OTHER">Other</option>
              </select>
            </div>

            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModalAction(null)}
                className="min-h-[42px] cursor-pointer rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                {t.screen2.cancel}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmToggle}
                className="min-h-[42px] cursor-pointer rounded-lg bg-[#0F2942] px-4 text-sm font-semibold text-white hover:bg-[#163b5e] disabled:opacity-60"
              >
                {busy ? t.common.loading : t.screen2.confirmAction}
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      {/* Deletion Request Dialog */}
      <Dialog.Root open={deletePurpose !== null} onOpenChange={(o) => !o && setDeletePurpose(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <Dialog.Title className="text-lg font-bold text-slate-900">
              {t.screen2.deleteTitle}
            </Dialog.Title>
            <Dialog.Description className="mt-2 text-sm text-slate-700">
              {t.screen2.deleteBody}
            </Dialog.Description>
            {deletePurpose?.legal_hold_reason ? (
              <p className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-950">
                {deletePurpose.legal_hold_reason}
              </p>
            ) : null}
            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeletePurpose(null)}
                className="min-h-[42px] cursor-pointer rounded-lg border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800"
              >
                {t.screen2.cancel}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmDelete}
                className="min-h-[42px] cursor-pointer rounded-lg bg-[#B42318] px-4 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60"
              >
                {busy ? t.common.loading : t.screen2.confirmDelete}
              </button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      <NoticeViewerModal
        noticeVersionId={noticeModalId}
        open={noticeModalId !== null}
        onOpenChange={(o) => !o && setNoticeModalId(null)}
      />
    </div>
  );
}
