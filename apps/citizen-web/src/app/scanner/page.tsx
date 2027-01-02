"use client";

import React from "react";
import { AlertTriangle, Cpu, FileUp, Lock, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import type { AIProviderHealthResponse, LanguageCode, NoticeAnalysisResponse } from "@aether/shared-types";
import { DemoLoginGate } from "@/components/AppShell";
import {
  ApiError,
  fetchAIProviderStatus,
  postAnalyzeNoticeFile,
  postAnalyzeNoticeJson,
  useCitizenSession,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

export default function ScannerPage() {
  const { session, loadingSession, csrfToken } = useCitizenSession();
  const { lang, t } = useI18n();

  const [outputLang, setOutputLang] = React.useState<LanguageCode>(lang);
  const [noticeText, setNoticeText] = React.useState("");
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [result, setResult] = React.useState<NoticeAnalysisResponse | null>(null);
  const [providerStatus, setProviderStatus] = React.useState<AIProviderHealthResponse | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    setOutputLang(lang);
  }, [lang]);

  React.useEffect(() => {
    if (!session) return;
    let active = true;
    fetchAIProviderStatus()
      .then((res) => {
        if (active) setProviderStatus(res);
      })
      .catch(() => {
        if (active) setProviderStatus(null);
      });
    return () => {
      active = false;
    };
  }, [session]);

  const runPreset = async (preset: "telecom_signup_dark_patterns" | "transit_app_excessive_gps") => {
    setBusy(true);
    setError(null);
    try {
      const res = await postAnalyzeNoticeJson(
        { sample_preset: preset, output_lang: outputLang },
        csrfToken
      );
      setResult(res);
    } catch (e) {
      setError(e instanceof ApiError ? `${e.code}: ${e.message}` : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = selectedFile
        ? await postAnalyzeNoticeFile(selectedFile, outputLang, csrfToken)
        : await postAnalyzeNoticeJson({ notice_text: noticeText, output_lang: outputLang }, csrfToken);
      setResult(res);
    } catch (err) {
      setError(err instanceof ApiError ? `${err.code}: ${err.message}` : String(err));
    } finally {
      setBusy(false);
    }
  };

  if (loadingSession) return <p className="py-10 text-center text-sm">{t.common.loading}</p>;
  if (!session) return <DemoLoginGate />;

  const isLiveEligible = Boolean(providerStatus?.live_gemini_eligible && providerStatus.status === "LIVE_READY");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0F2942] sm:text-3xl">
          {t.screen3.heading}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-700">{t.screen3.subheading}</p>
      </div>

      {/* Live Backend Provider & Policy Gate Status (never fakes live Gemini) */}
      <section
        aria-label={t.screen3.providerCardTitle}
        data-testid="ai-provider-status-card"
        className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-bold text-[#0F2942]">
            <Cpu className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <span>
              {isLiveEligible
                ? t.screen3.providerModeLive
                : providerStatus?.status === "SYNTHETIC_DEMO_READY"
                  ? t.screen3.providerModeSynthetic
                  : t.screen3.providerModeBlocked}
            </span>
          </div>
          <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
            <span
              className={`rounded-full px-2.5 py-0.5 ${
                isLiveEligible ? "bg-emerald-100 text-emerald-950" : "bg-slate-100 text-slate-900"
              }`}
            >
              External AI: {isLiveEligible ? `ENABLED (${providerStatus?.model_id})` : "DISABLED"}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 ${
                providerStatus?.ocr_masking_enabled
                  ? "bg-emerald-100 text-emerald-950"
                  : "bg-amber-100 text-amber-950"
              }`}
            >
              {providerStatus?.ocr_masking_enabled ? t.screen3.piiMaskingOn : t.screen3.piiMaskingOff}
            </span>
          </div>
        </div>
        <p className="mt-2 flex items-start gap-2 text-xs text-slate-700">
          {isLiveEligible ? (
            <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" aria-hidden="true" />
          ) : (
            <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" aria-hidden="true" />
          )}
          <span>
            {isLiveEligible ? t.screen3.externalEnabledText : t.screen3.externalDisabledText}
          </span>
        </p>
      </section>

      <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-blue-50 p-3.5 text-xs text-blue-950">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{t.screen3.privacyBanner}</span>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap gap-2.5">
          <button
            type="button"
            disabled={busy}
            onClick={() => runPreset("telecom_signup_dark_patterns")}
            className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-xl bg-[#0F2942] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163b5e] disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {t.screen3.preset1Btn}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => runPreset("transit_app_excessive_gps")}
            className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-50 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {t.screen3.preset2Btn}
          </button>
        </div>

        <form onSubmit={handleCustomSubmit} className="space-y-4 border-t border-slate-100 pt-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="scan-lang" className="block text-xs font-semibold text-slate-700">
                {t.screen3.langLabel}
              </label>
              <select
                id="scan-lang"
                value={outputLang}
                onChange={(e) => setOutputLang(e.target.value as LanguageCode)}
                className="mt-1 min-h-[42px] w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900"
              >
                <option value="en">English (EN)</option>
                <option value="hi">हिन्दी (HI)</option>
                <option value="mr">मराठी (MR)</option>
              </select>
            </div>
            <div>
              <label htmlFor="notice-file" className="block text-xs font-semibold text-slate-700">
                {t.screen3.uploadLabel}
              </label>
              <input
                id="notice-file"
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="mt-1 block min-h-[42px] w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs text-slate-800"
              />
            </div>
          </div>

          <div>
            <label htmlFor="notice-textarea" className="block text-xs font-semibold text-slate-700">
              {t.screen3.pasteLabel}
            </label>
            <textarea
              id="notice-textarea"
              rows={4}
              value={noticeText}
              onChange={(e) => setNoticeText(e.target.value)}
              placeholder="Paste consent text or onboarding terms to test fail-closed screening..."
              className="mt-1 w-full rounded-xl border border-slate-300 p-3 text-sm text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={busy || (!selectedFile && !noticeText.trim())}
            className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-xl border border-[#0F2942] bg-white px-5 py-2.5 text-sm font-semibold text-[#0F2942] hover:bg-slate-50 disabled:opacity-50"
          >
            <FileUp className="h-4 w-4" aria-hidden="true" />
            {busy ? t.screen3.analyzing : t.screen3.analyzeBtn}
          </button>
        </form>
      </section>

      {error ? (
        <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm font-medium text-amber-950">
          {t.common.errorPrefix} {error}
        </div>
      ) : null}

      {result ? (
        <section aria-label="AI Scan Findings" className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-950">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                {t.screen3.draftBadge}
              </span>
              <span className="text-sm font-bold text-red-800">
                Risk Score: {result.overall_risk_score}/100
              </span>
            </div>

            <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-700">
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium">
                {t.screen3.resultProviderLabel} {result.provider_mode || "synthetic_demo_offline"} ({result.model_id || "synthetic-fixture"})
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium">
                {t.screen3.resultPiiLabel}{" "}
                {result.pii_redacted
                  ? `Masked ${result.redacted_entity_count} items before AI`
                  : "0 raw PII detected/transmitted"}
              </span>
              {result.preselected_consent_detected ? (
                <span className="rounded bg-red-100 px-2 py-0.5 font-semibold text-red-900">
                  Pre-selected Consent Detected
                </span>
              ) : null}
              {result.bundled_consent_detected ? (
                <span className="rounded bg-red-100 px-2 py-0.5 font-semibold text-red-900">
                  Bundled Consent Detected
                </span>
              ) : null}
              {result.excessive_collection_detected ? (
                <span className="rounded bg-red-100 px-2 py-0.5 font-semibold text-red-900">
                  Excessive Data Requested
                </span>
              ) : null}
            </div>

            {result.prompt_injection_flagged ? (
              <div className="mt-3 flex items-center gap-2 rounded-xl border border-red-300 bg-red-50 p-3 text-xs font-semibold text-red-900">
                <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{t.screen3.promptInjectionAlert}</span>
              </div>
            ) : null}

            {result.requires_human_review ? (
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <strong>{t.screen3.humanReviewTitle}:</strong> {result.human_review_reason}
                </div>
              </div>
            ) : null}

            <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm leading-relaxed text-slate-900">
              {result.localized_plain_summary}
            </p>
            {result.confidence_limitations ? (
              <p className="mt-2 text-xs text-slate-700">
                <strong>{t.screen3.limitationsTitle}:</strong> {result.confidence_limitations}
              </p>
            ) : null}
            <p className="mt-1 text-xs text-slate-600">{result.disclaimer}</p>
          </div>

          {/* Evidence vs Interpretation Cards */}
          <div className="space-y-3">
            <h2 className="text-base font-bold text-[#0F2942]">{t.screen3.issuesHeading}</h2>
            {result.detected_issues.map((issue, idx) => (
              <article key={idx} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-bold text-red-900">
                    {issue.issue_type} · {issue.severity}
                  </span>
                  <span className="text-xs font-semibold text-slate-700">
                    Confidence: {Math.round(issue.confidence * 100)}%
                  </span>
                </div>

                <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <div className="text-[11px] font-bold text-slate-700">{t.screen3.evidenceTitle}</div>
                    <blockquote className="mt-1 text-xs italic text-slate-900">
                      “{issue.evidence_quote}”
                    </blockquote>
                  </div>
                  <div className="rounded-xl border border-blue-100 bg-blue-50/60 p-3">
                    <div className="text-[11px] font-bold text-blue-950">{t.screen3.interpretationTitle}</div>
                    <p className="mt-1 text-xs text-slate-900">{issue.interpretation}</p>
                  </div>
                </div>

                <p className="mt-3 text-xs font-medium text-emerald-950">
                  <strong>{t.screen3.recommendationTitle}:</strong> {issue.recommendation_localized}
                </p>
              </article>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
