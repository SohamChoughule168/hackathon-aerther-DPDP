"use client";

import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { CheckCircle2, Download, FileText, ShieldCheck, X } from "lucide-react";
import type { AuditTimelineItem, ReceiptVerificationResponse } from "@aether/shared-types";
import { DemoLoginGate } from "@/components/AppShell";
import { NoticeViewerModal } from "@/components/NoticeViewerModal";
import {
  downloadAuditExport,
  fetchAuditHistory,
  fetchVerifyChain,
  fetchVerifyReceipt,
  useCitizenSession,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

export default function HistoryPage() {
  const { session, loadingSession } = useCitizenSession();
  const { t, formatIstDate } = useI18n();

  const [items, setItems] = React.useState<AuditTimelineItem[]>([]);
  const [fiduciaryFilter, setFiduciaryFilter] = React.useState<string>("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [chainSummary, setChainSummary] = React.useState<{
    chain_valid: boolean;
    anchor_verified: boolean;
    event_count: number;
    scope_notice: string;
  } | null>(null);
  const [receiptVerify, setReceiptVerify] = React.useState<ReceiptVerificationResponse | null>(null);
  const [noticeModalId, setNoticeModalId] = React.useState<string | null>(null);

  const loadHistory = React.useCallback(async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAuditHistory(session.user_id, fiduciaryFilter || undefined);
      setItems(data.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load history");
    } finally {
      setLoading(false);
    }
  }, [session, fiduciaryFilter]);

  React.useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleVerifyChain = async () => {
    if (!session) return;
    try {
      const res = await fetchVerifyChain(session.user_id);
      setChainSummary(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chain verification failed");
    }
  };

  const handleVerifyReceipt = async (receiptId: string) => {
    try {
      const res = await fetchVerifyReceipt(receiptId);
      setReceiptVerify(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Receipt verification failed");
    }
  };

  if (loadingSession) return <p className="py-10 text-center text-sm">{t.common.loading}</p>;
  if (!session) return <DemoLoginGate />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0F2942] sm:text-3xl">
          {t.screen4.heading}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-700">{t.screen4.subheading}</p>
      </div>

      {/* Proof Boundary Contrast Box */}
      <section className="grid grid-cols-1 gap-3 md:grid-cols-2">
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
          <h2 className="text-sm font-bold text-emerald-950">{t.screen4.provesTitle}</h2>
          <p className="mt-1 text-xs text-emerald-900">{t.screen4.provesBody}</p>
        </div>
        <div className="rounded-2xl border border-amber-300 bg-amber-50/80 p-4">
          <h2 className="text-sm font-bold text-amber-950">{t.screen4.doesNotProveTitle}</h2>
          <p className="mt-1 text-xs text-amber-950">{t.screen4.doesNotProveBody}</p>
        </div>
      </section>

      {/* Actions & Filters */}
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleVerifyChain}
            className="inline-flex min-h-[42px] cursor-pointer items-center gap-2 rounded-xl bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163b5e]"
          >
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            {t.screen4.verifyChainBtn}
          </button>
          <button
            type="button"
            onClick={() => downloadAuditExport(session.user_id, "json")}
            className="inline-flex min-h-[42px] cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            {t.screen4.exportJsonBtn}
          </button>
          <button
            type="button"
            onClick={() => downloadAuditExport(session.user_id, "pdf")}
            className="inline-flex min-h-[42px] cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            {t.screen4.exportPdfBtn}
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {[
            { id: "", label: "All" },
            { id: "reliance", label: "Reliance" },
            { id: "best", label: "BEST" },
            { id: "tata", label: "Tata" },
          ].map((f) => (
            <button
              key={f.id || "all"}
              type="button"
              onClick={() => setFiduciaryFilter(f.id)}
              className={`min-h-[38px] cursor-pointer rounded-lg px-3 text-xs font-semibold ${
                fiduciaryFilter === f.id
                  ? "bg-blue-700 text-white"
                  : "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </section>

      {chainSummary ? (
        <div role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-xs text-emerald-950">
          <div className="flex items-center gap-2 font-bold">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {t.screen4.chainStatus} {chainSummary.chain_valid ? "VERIFIED" : "BROKEN"} ·{" "}
            {t.screen4.anchorStatus} {chainSummary.anchor_verified ? "VERIFIED" : "UNVERIFIED"} (
            {chainSummary.event_count} events)
          </div>
          <p className="mt-1">{chainSummary.scope_notice}</p>
        </div>
      ) : null}

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          {error}
        </div>
      ) : null}

      {loading ? <p className="text-sm text-slate-600">{t.common.loading}</p> : null}

      <ol className="space-y-3">
        {items.map((ev) => (
          <li
            key={ev.audit_event_id}
            className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-[#0F2942] px-2 py-0.5 text-xs font-bold text-white">
                  #{ev.user_chain_seq}
                </span>
                <span className="text-sm font-bold text-slate-900">{ev.action}</span>
                <span className="rounded-md border border-slate-300 bg-slate-50 px-2 py-0.5 text-xs font-semibold text-slate-700">
                  {ev.fiduciary_slug.toUpperCase()}
                </span>
                <span className="rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-900">
                  {ev.webhook_status}
                </span>
              </div>
              <time className="text-xs font-medium text-slate-600">
                {formatIstDate(ev.created_at)}
              </time>
            </div>

            <div className="mt-2 grid grid-cols-1 gap-2 text-xs text-slate-700 sm:grid-cols-3">
              <div>
                <strong>Basis:</strong> {ev.processing_basis} ({ev.legitimate_use_subground})
              </div>
              <div>
                <strong>Event Hash:</strong> <code>{ev.event_hash.slice(0, 18)}…</code>
              </div>
              <div>
                <strong>TX / Corr:</strong>{" "}
                <code>{ev.simulator_tx_ref || ev.correlation_id.slice(0, 12)}</code>
              </div>
            </div>

            {ev.sharing_metadata ? (
              <div className="mt-2 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-xs text-blue-950">
                <strong>Rule 4 Sharing Record:</strong> Shared with{" "}
                {String(ev.sharing_metadata["transferee_slug"] || "partner")} (Simulated)
              </div>
            ) : null}

            <div className="mt-3 flex flex-wrap gap-2">
              {ev.notice_version_id ? (
                <button
                  type="button"
                  onClick={() => setNoticeModalId(ev.notice_version_id)}
                  className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                >
                  <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                  {t.screen4.viewNoticeBtn}
                </button>
              ) : null}
              {ev.receipt_id ? (
                <button
                  type="button"
                  onClick={() => handleVerifyReceipt(ev.receipt_id!)}
                  className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 text-xs font-semibold text-emerald-950 hover:bg-emerald-100"
                >
                  <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  {t.screen4.verifyReceiptBtn}
                </button>
              ) : null}
            </div>
          </li>
        ))}
      </ol>

      <Dialog.Root open={receiptVerify !== null} onOpenChange={(o) => !o && setReceiptVerify(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <Dialog.Title className="text-lg font-bold text-slate-900">
                Receipt Cryptographic Verification
              </Dialog.Title>
              <Dialog.Close
                aria-label={t.common.close}
                className="inline-flex min-h-[36px] min-w-[36px] cursor-pointer items-center justify-center rounded-lg border border-slate-200"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Dialog.Close>
            </div>
            {receiptVerify ? (
              <div className="mt-4 space-y-2 text-xs text-slate-800">
                <div>
                  <strong>Receipt Ref:</strong> {receiptVerify.receipt_ref}
                </div>
                <div>
                  <strong>Ed25519 Signature Valid:</strong>{" "}
                  {receiptVerify.signature_valid ? "TRUE" : "FALSE"}
                </div>
                <div>
                  <strong>SHA-256 Chain Valid:</strong>{" "}
                  {receiptVerify.hash_chain_valid ? "TRUE" : "FALSE"}
                </div>
                <div>
                  <strong>Anchor Root Verified:</strong>{" "}
                  {receiptVerify.anchor_verified ? "TRUE" : "FALSE"}
                </div>
                <p className="mt-2 rounded-lg bg-slate-50 p-3 text-slate-700">
                  {receiptVerify.scope_notice}
                </p>
              </div>
            ) : null}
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
