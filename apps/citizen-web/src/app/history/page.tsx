"use client";

import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { CheckCircle2, Download, FileText, GitCommitHorizontal, ShieldAlert, ShieldCheck, X } from "lucide-react";
import type {
  AnchorHealthResponse,
  AuditTimelineItem,
  ChainVerificationResponse,
  MerkleProofBundle,
  ReceiptVerificationResponse,
} from "@aether/shared-types";
import { DemoLoginGate } from "@/components/AppShell";
import { NoticeViewerModal } from "@/components/NoticeViewerModal";
import {
  downloadAuditExport,
  fetchAnchorHealth,
  fetchAuditHistory,
  fetchEventMerkleProof,
  fetchVerifyChain,
  fetchVerifyReceipt,
  useCitizenSession,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

function renderAnchorBadge(
  anchorStatus: string | undefined,
  t: ReturnType<typeof useI18n>["t"]
): { label: string; style: string } {
  switch (anchorStatus) {
    case "EXTERNAL_WORM_VERIFIED":
      return {
        label: t.screen4.badgeExternalVerified,
        style: "border-emerald-300 bg-emerald-50 text-emerald-950",
      };
    case "EXTERNAL_WORM_PENDING":
    case "EXTERNAL_WORM_CLAIMED":
      return {
        label: t.screen4.badgeExternalPending,
        style: "border-amber-300 bg-amber-50 text-amber-950",
      };
    case "ANCHOR_VERIFICATION_FAILED":
      return {
        label: t.screen4.badgeVerificationFailed,
        style: "border-red-300 bg-red-50 text-red-900",
      };
    case "ANCHOR_FAILED":
      return {
        label: t.screen4.badgeAnchorUnavailable,
        style: "border-red-300 bg-red-50 text-red-900",
      };
    default:
      return {
        label: t.screen4.badgeLocalCreated,
        style: "border-slate-300 bg-slate-100 text-slate-800",
      };
  }
}

export default function HistoryPage() {
  const { session, loadingSession } = useCitizenSession();
  const { t, formatIstDate } = useI18n();

  const [items, setItems] = React.useState<AuditTimelineItem[]>([]);
  const [fiduciaryFilter, setFiduciaryFilter] = React.useState<string>("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [anchorHealth, setAnchorHealth] = React.useState<AnchorHealthResponse | null>(null);
  const [chainSummary, setChainSummary] = React.useState<ChainVerificationResponse | null>(null);
  const [receiptVerify, setReceiptVerify] = React.useState<ReceiptVerificationResponse | null>(null);
  const [merkleProof, setMerkleProof] = React.useState<MerkleProofBundle | null>(null);
  const [noticeModalId, setNoticeModalId] = React.useState<string | null>(null);

  const loadHistory = React.useCallback(async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const [data, health] = await Promise.all([
        fetchAuditHistory(session.user_id, fiduciaryFilter || undefined),
        fetchAnchorHealth(),
      ]);
      setItems(data.items);
      setAnchorHealth(health);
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

  const handleInspectMerkle = async (auditEventId: string) => {
    try {
      const res = await fetchEventMerkleProof(auditEventId);
      setMerkleProof(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Merkle proof unavailable");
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

      {/* Honest External WORM Checkpoint Status */}
      {anchorHealth ? (
        <section
          data-testid="audit-anchor-status-card"
          className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-sm font-bold text-[#0F2942]">
              <GitCommitHorizontal className="h-4 w-4" aria-hidden="true" />
              {t.screen4.anchorHealthTitle}
            </h2>
            <span
              className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                anchorHealth.external_worm_configured && anchorHealth.verified_external_count > 0
                  ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                  : anchorHealth.failed_count > 0
                  ? "border-red-300 bg-red-50 text-red-900"
                  : "border-slate-300 bg-slate-100 text-slate-800"
              }`}
            >
              {anchorHealth.provider_name === "gcs_worm"
                ? anchorHealth.pending_count > 0
                  ? `${t.screen4.badgeExternalPending} (${anchorHealth.pending_count})`
                  : anchorHealth.failed_count > 0
                  ? `${t.screen4.badgeAnchorUnavailable} (${anchorHealth.failed_count})`
                  : t.screen4.badgeExternalVerified
                : "SIMULATED_LOCAL (Offline Demo)"}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-700">
            Latest Merkle Checkpoint: <strong>#{anchorHealth.latest_checkpoint_seq}</strong> · Key:{" "}
            <code>{anchorHealth.active_key_id}</code> ({anchorHealth.signer_trust_level}) · External Verified:{" "}
            <strong>{anchorHealth.verified_external_count}</strong> · Pending:{" "}
            <strong>{anchorHealth.pending_count}</strong>
          </p>
        </section>
      ) : null}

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
        <div
          role="status"
          className={`rounded-xl border p-4 text-xs ${
            chainSummary.chain_valid && chainSummary.anchor_verified
              ? "border-emerald-300 bg-emerald-50 text-emerald-950"
              : "border-amber-300 bg-amber-50 text-amber-950"
          }`}
        >
          <div className="flex flex-wrap items-center gap-2 font-bold">
            {chainSummary.chain_valid && chainSummary.anchor_verified ? (
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            )}
            {t.screen4.chainStatus} {chainSummary.chain_valid ? "VERIFIED" : "BROKEN"} ·{" "}
            {t.screen4.anchorStatus}{" "}
            {chainSummary.external_worm_verified
              ? "EXTERNAL WORM VERIFIED"
              : chainSummary.anchor_status === "SIMULATED_LOCAL"
              ? "VERIFIED (SIMULATED_LOCAL)"
              : chainSummary.anchor_status || (chainSummary.anchor_verified ? "VERIFIED" : "UNVERIFIED")}{" "}
            ({chainSummary.event_count} events)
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
        {items.map((ev) => {
          const badge = renderAnchorBadge(ev.anchor_status, t);
          return (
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
                  <span className={`rounded-md border px-2 py-0.5 text-xs font-semibold ${badge.style}`}>
                    {badge.label}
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
                  <strong>Checkpoint / Global:</strong>{" "}
                  <code>
                    {ev.checkpoint_seq ? `#${ev.checkpoint_seq} (g:${ev.global_seq})` : "Pending"}
                  </code>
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
                {ev.checkpoint_id ? (
                  <button
                    type="button"
                    onClick={() => handleInspectMerkle(ev.audit_event_id)}
                    className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-lg border border-blue-300 bg-blue-50 px-3 text-xs font-semibold text-blue-950 hover:bg-blue-100"
                  >
                    <GitCommitHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
                    {t.screen4.viewProofBtn}
                  </button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ol>

      {/* Receipt Verification Modal */}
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
                  <strong>Anchor Mode:</strong> {receiptVerify.anchor_status || "SIMULATED_LOCAL"} (
                  External WORM: {receiptVerify.external_worm_verified ? "TRUE" : "FALSE"})
                </div>
                <p className="mt-2 rounded-lg bg-slate-50 p-3 text-slate-700">
                  {receiptVerify.scope_notice}
                </p>
              </div>
            ) : null}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      {/* Merkle Inclusion Proof Modal */}
      <Dialog.Root open={merkleProof !== null} onOpenChange={(o) => !o && setMerkleProof(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[85vh] w-[94vw] max-w-lg -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <Dialog.Title className="text-lg font-bold text-slate-900">
                Merkle Inclusion & External Anchor Proof
              </Dialog.Title>
              <Dialog.Close
                aria-label={t.common.close}
                className="inline-flex min-h-[36px] min-w-[36px] cursor-pointer items-center justify-center rounded-lg border border-slate-200"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Dialog.Close>
            </div>
            {merkleProof ? (
              <div className="mt-4 space-y-2 text-xs text-slate-800">
                <div>
                  <strong>Checkpoint:</strong> #{merkleProof.checkpoint_seq} (Global seq #{merkleProof.global_seq}, leaf {merkleProof.leaf_index + 1}/{merkleProof.total_leaves})
                </div>
                <div>
                  <strong>Anchor State:</strong> {merkleProof.anchor_status} · External WORM:{" "}
                  {merkleProof.external_worm_verified ? "VERIFIED" : "FALSE"} · Retention:{" "}
                  {merkleProof.retention_mode || "SIMULATED_NONE"}
                </div>
                <div>
                  <strong>Merkle Proof Valid:</strong> {merkleProof.merkle_proof_valid ? "TRUE" : "FALSE"} ·{" "}
                  <strong>Manifest Ed25519 Valid:</strong> {merkleProof.signature_valid ? "TRUE" : "FALSE"} (
                  <code>{merkleProof.key_id}</code>)
                </div>
                <div>
                  <strong>Merkle Root:</strong> <code className="break-all">{merkleProof.merkle_root}</code>
                </div>
                <div>
                  <strong>Object Ref:</strong>{" "}
                  <code className="break-all">{merkleProof.external_anchor_ref || "N/A"}</code>
                  {merkleProof.object_generation ? ` (gen: ${merkleProof.object_generation})` : ""}
                </div>
                <div>
                  <strong>Inclusion Sibling Steps ({merkleProof.proof_steps.length}):</strong>
                  <pre className="mt-1 max-h-36 overflow-auto rounded-lg bg-slate-900 p-2 text-[11px] text-slate-100">
                    {JSON.stringify(merkleProof.proof_steps, null, 2)}
                  </pre>
                </div>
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
