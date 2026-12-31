"use client";

import React from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { FileText, X } from "lucide-react";
import type { LanguageCode, NoticeRecord } from "@aether/shared-types";
import { fetchNoticeRecord } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

export function NoticeViewerModal({
  noticeVersionId,
  open,
  onOpenChange,
}: {
  noticeVersionId: string | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { lang, formatIstDate, t } = useI18n();
  const [notice, setNotice] = React.useState<NoticeRecord | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open || !noticeVersionId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchNoticeRecord(noticeVersionId, lang as LanguageCode)
      .then((res) => {
        if (!cancelled) setNotice(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load notice");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, noticeVersionId, lang]);

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 max-h-[85vh] w-[92vw] max-w-2xl -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <FileText className="h-5 w-5 text-blue-700" aria-hidden="true" />
              <Dialog.Title className="text-lg font-bold text-slate-900">
                {notice?.title || "7-Year Archived Consent Notice"}
              </Dialog.Title>
            </div>
            <Dialog.Close
              aria-label={t.common.close}
              className="inline-flex min-h-[36px] min-w-[36px] cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Dialog.Close>
          </div>
          <Dialog.Description className="mt-1 text-xs text-slate-600">
            Rule 4 immutable archived notice version preserved separately from raw PII.
          </Dialog.Description>

          {loading ? <p className="mt-4 text-sm text-slate-600">{t.common.loading}</p> : null}
          {error ? <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-900">{error}</p> : null}
          {notice && !loading ? (
            <div className="mt-4 space-y-3 text-sm">
              <div className="grid grid-cols-1 gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs sm:grid-cols-2">
                <div>
                  <span className="font-semibold text-slate-700">Notice Version ID:</span>{" "}
                  <code className="break-all text-slate-900">{notice.notice_version_id}</code>
                </div>
                <div>
                  <span className="font-semibold text-slate-700">Version:</span> {notice.notice_version}
                </div>
                <div>
                  <span className="font-semibold text-slate-700">Retain Until:</span>{" "}
                  {formatIstDate(notice.retention_until)}
                </div>
                <div>
                  <span className="font-semibold text-slate-700">SHA-256 Hash:</span>{" "}
                  <code className="break-all text-slate-900">{notice.notice_sha256.slice(0, 24)}…</code>
                </div>
              </div>
              <pre className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-white p-4 font-sans text-sm leading-relaxed text-slate-800">
                {notice.full_notice_text}
              </pre>
            </div>
          ) : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
