"use client";

import React from "react";
import Link from "next/link";
import * as Dialog from "@radix-ui/react-dialog";
import { ArrowRight, HelpCircle, Info, ShieldAlert, X } from "lucide-react";
import type { DashboardResponse } from "@aether/shared-types";
import { DemoLoginGate } from "@/components/AppShell";
import { SimulatorBadge } from "@/components/StatusBadge";
import { fetchDashboard, useCitizenSession } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n";

export default function FootprintPage() {
  const { session, loadingSession } = useCitizenSession();
  const { lang, t } = useI18n();
  const [dashboard, setDashboard] = React.useState<DashboardResponse | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [companyFilter, setCompanyFilter] = React.useState<string>("");
  const [severityFilter, setSeverityFilter] = React.useState<string>("");
  const [whyOpen, setWhyOpen] = React.useState(false);

  const loadData = React.useCallback(async () => {
    if (!session) return;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDashboard(session.user_id, {
        company: companyFilter || undefined,
        severity: severityFilter || undefined,
        lang,
      });
      setDashboard(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [session, companyFilter, severityFilter, lang]);

  React.useEffect(() => {
    loadData();
  }, [loadData]);

  if (loadingSession) {
    return <p className="py-10 text-center text-sm text-slate-600">{t.common.loading}</p>;
  }
  if (!session) {
    return <DemoLoginGate />;
  }

  const score = dashboard?.privacy_exposure_index.index ?? 0;
  const strokeDash = Math.max(4, Math.round((score / 100) * 264));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F2942] sm:text-3xl">
            {t.screen1.heading}
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-700">{t.screen1.subheading}</p>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          {t.common.errorPrefix} {error}
        </div>
      ) : null}

      {/* Hero Row: Deterministic Illustrative Privacy Exposure Index + Summary Metrics */}
      <section aria-labelledby="exposure-heading" className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <h2 id="exposure-heading" className="text-base font-bold text-slate-900">
              {t.screen1.exposureTitle}
            </h2>
            <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
              Illustrative
            </span>
          </div>
          <p className="mt-1 text-xs font-medium text-slate-600">{t.screen1.exposureBadge}</p>

          <div className="mt-4 flex items-center gap-5">
            <svg
              width="104"
              height="104"
              viewBox="0 0 100 100"
              role="img"
              aria-label={`Illustrative Privacy Exposure Index: ${score} out of 100`}
              className="shrink-0"
            >
              <circle cx="50" cy="50" r="42" fill="none" stroke="#E2E8F0" strokeWidth="10" />
              <circle
                cx="50"
                cy="50"
                r="42"
                fill="none"
                stroke={score >= 25 ? "#B42318" : score >= 15 ? "#9A4D00" : "#065F46"}
                strokeWidth="10"
                strokeDasharray={`${strokeDash} 264`}
                strokeLinecap="round"
                transform="rotate(-90 50 50)"
              />
              <text
                x="50"
                y="50"
                textAnchor="middle"
                dominantBaseline="central"
                className="fill-[#0F2942] text-2xl font-bold"
              >
                {score}
              </text>
            </svg>
            <div className="space-y-2">
              <div className="text-3xl font-extrabold text-[#0F2942]">
                {score} <span className="text-base font-semibold text-slate-600">/ 100</span>
              </div>
              <button
                type="button"
                onClick={() => setWhyOpen(true)}
                className="inline-flex min-h-[40px] cursor-pointer items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-900 hover:bg-blue-100"
              >
                <HelpCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                {t.screen1.whyBtn.replace("{score}", String(score))}
              </button>
            </div>
          </div>
        </div>

        <dl className="grid grid-cols-2 gap-3 lg:col-span-7">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <dt className="text-xs font-semibold text-slate-600">{t.screen1.summary.connected}</dt>
            <dd className="mt-2 text-2xl font-bold text-[#0F2942]">
              {dashboard?.summary.connected_fiduciaries ?? 3}
            </dd>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <dt className="text-xs font-semibold text-slate-600">{t.screen1.summary.optionalActive}</dt>
            <dd className="mt-2 text-2xl font-bold text-blue-800">
              {dashboard?.summary.active_optional_consents ?? 0}
            </dd>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <dt className="text-xs font-semibold text-slate-600">{t.screen1.summary.requiredHold}</dt>
            <dd className="mt-2 text-2xl font-bold text-amber-900">
              {dashboard?.summary.mandatory_or_legal_hold_count ?? 0}
            </dd>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <dt className="text-xs font-semibold text-slate-600">{t.screen1.summary.riskFlags}</dt>
            <dd className="mt-2 text-2xl font-bold text-red-800">
              {dashboard?.summary.risk_flag_count ?? 0}
            </dd>
          </div>
        </dl>
      </section>

      {/* Filter Bar */}
      <section aria-label="Filters" className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-700">{t.screen1.filters.companyLabel}</span>
            {[
              { id: "", label: t.screen1.filters.allCompanies },
              { id: "reliance", label: "Reliance" },
              { id: "best", label: "BEST" },
              { id: "tata", label: "Tata" },
            ].map((opt) => (
              <button
                key={opt.id || "all"}
                type="button"
                onClick={() => setCompanyFilter(opt.id)}
                aria-pressed={companyFilter === opt.id}
                className={`min-h-[38px] cursor-pointer rounded-lg px-3 text-xs font-semibold ${
                  companyFilter === opt.id
                    ? "bg-[#0F2942] text-white"
                    : "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-700">{t.screen1.filters.severityLabel}</span>
            {[
              { id: "", label: t.screen1.filters.allSeverities },
              { id: "HIGH", label: "HIGH" },
              { id: "MEDIUM", label: "MEDIUM" },
              { id: "LEGAL_HOLD", label: "Legal Hold" },
            ].map((opt) => (
              <button
                key={opt.id || "all-sev"}
                type="button"
                onClick={() => setSeverityFilter(opt.id)}
                aria-pressed={severityFilter === opt.id}
                className={`min-h-[38px] cursor-pointer rounded-lg px-3 text-xs font-semibold ${
                  severityFilter === opt.id
                    ? "bg-blue-700 text-white"
                    : "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <p aria-live="polite" className="mt-2.5 text-xs font-medium text-slate-600">
          {t.screen1.filters.showing
            .replace("{shown}", String(dashboard?.fiduciaries.length ?? 0))
            .replace("{total}", String(dashboard?.summary.connected_fiduciaries ?? 3))}
        </p>
      </section>

      {/* Fiduciary Simulator Cards */}
      {loading && !dashboard ? (
        <p className="py-6 text-sm text-slate-600">{t.common.loading}</p>
      ) : (
        <section aria-label="Connected Fiduciary Simulators" className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {(dashboard?.fiduciaries || []).map((card) => (
            <article
              key={card.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <SimulatorBadge label={t.screen1.card.simulatorBadge} />
                  <span className="text-xs font-semibold text-slate-600">
                    {t.screen1.card.dpdpScore} {card.dpdp_score}/100
                  </span>
                </div>
                <h3 className="mt-3 text-lg font-bold text-[#0F2942]">{card.name}</h3>
                <p className="text-xs text-slate-600">{card.category}</p>

                <dl className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                  <div>
                    <dt className="text-slate-600">{t.screen1.card.optionalActive}</dt>
                    <dd className="font-bold text-slate-900">{card.active_optional_count}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-600">{t.screen1.card.required}</dt>
                    <dd className="font-bold text-emerald-900">{card.mandatory_count}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-600">{t.screen1.card.legalHold}</dt>
                    <dd className="font-bold text-amber-900">{card.legal_hold_count}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-600">{t.screen1.card.riskFlags}</dt>
                    <dd className="font-bold text-red-800">
                      {card.risk_flag_count} ({card.highest_risk_severity})
                    </dd>
                  </div>
                </dl>
                <p className="mt-3 text-xs text-slate-600">
                  <span className="font-semibold">{t.screen1.card.lastWebhook}</span> {card.last_webhook_status}
                </p>
              </div>

              <Link
                href={`/fiduciaries/${card.slug}`}
                className="mt-4 inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-[#0F2942] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#163b5e]"
              >
                <span>{t.screen1.card.manageBtn}</span>
                <ArrowRight className="h-4 w-4 shrink-0" aria-hidden="true" />
              </Link>
            </article>
          ))}
        </section>
      )}

      {/* Breakdown Dialog */}
      <Dialog.Root open={whyOpen} onOpenChange={setWhyOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-xs" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between gap-4">
              <Dialog.Title className="text-lg font-bold text-slate-900">
                {t.screen1.whyTitle}
              </Dialog.Title>
              <Dialog.Close
                aria-label={t.common.close}
                className="inline-flex min-h-[36px] min-w-[36px] cursor-pointer items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Dialog.Close>
            </div>
            <Dialog.Description className="mt-2 text-xs text-slate-700">
              {t.screen1.whyDesc}
            </Dialog.Description>
            <div className="mt-4 space-y-2 text-sm">
              {(dashboard?.privacy_exposure_index.breakdown || []).map((b) => (
                <div
                  key={b.factor}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2"
                >
                  <div>
                    <div className="font-semibold text-slate-800">{b.factor}</div>
                    <div className="text-xs text-slate-600">Count: {b.count}</div>
                  </div>
                  <div className="font-bold text-[#0F2942]">+{b.delta}</div>
                </div>
              ))}
            </div>
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-950">
              <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{dashboard?.privacy_exposure_index.methodology_note}</span>
            </div>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
