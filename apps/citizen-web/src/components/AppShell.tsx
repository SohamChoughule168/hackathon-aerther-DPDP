"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FileSearch, History, LogOut, ShieldCheck, Building2, UserCheck } from "lucide-react";
import type { LanguageCode } from "@aether/shared-types";
import { useI18n } from "@/lib/i18n";
import { useCitizenSession } from "@/lib/api-client";

const LANG_OPTIONS: Array<{ code: LanguageCode; label: string }> = [
  { code: "en", label: "EN" },
  { code: "hi", label: "हिन्दी" },
  { code: "mr", label: "मराठी" },
];

export function DemoLoginGate() {
  const { t, lang } = useI18n();
  const { loginDemo } = useCitizenSession();
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const handleLogin = async (profile: "aarav_demo" | "priya_demo") => {
    setBusy(profile);
    setError(null);
    try {
      await loginDemo(profile, lang);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section
      aria-labelledby="demo-login-heading"
      className="mx-auto my-8 max-w-xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8"
    >
      <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-800">
        <UserCheck className="h-6 w-6" aria-hidden="true" />
      </div>
      <h1 id="demo-login-heading" className="text-2xl font-bold tracking-tight text-slate-900">
        {t.auth.title}
      </h1>
      <p className="mt-2 text-sm text-slate-700">{t.auth.subtitle}</p>
      {error ? (
        <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-900">
          {error}
        </p>
      ) : null}
      <div className="mt-6 flex flex-col gap-3">
        <button
          type="button"
          onClick={() => handleLogin("aarav_demo")}
          disabled={busy !== null}
          className="min-h-[44px] w-full cursor-pointer rounded-xl bg-[#0F2942] px-4 py-3 text-left text-sm font-semibold text-white transition hover:bg-[#163b5e] disabled:opacity-60"
        >
          {busy === "aarav_demo" ? t.common.loading : t.auth.aaravBtn}
        </button>
        <button
          type="button"
          onClick={() => handleLogin("priya_demo")}
          disabled={busy !== null}
          className="min-h-[44px] w-full cursor-pointer rounded-xl border border-slate-300 bg-white px-4 py-3 text-left text-sm font-semibold text-slate-900 transition hover:bg-slate-50 disabled:opacity-60"
        >
          {busy === "priya_demo" ? t.common.loading : t.auth.priyaBtn}
        </button>
      </div>
    </section>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { lang, setLang, t } = useI18n();
  const { session, logout, patchLanguage } = useCitizenSession();

  const handleLangChange = async (next: LanguageCode) => {
    setLang(next);
    if (session) {
      try {
        await patchLanguage(next);
      } catch {
        // non-blocking preference sync
      }
    }
  };

  const navItems = [
    { href: "/", label: t.nav.footprint, icon: ShieldCheck, active: pathname === "/" },
    {
      href: "/fiduciaries/reliance",
      label: t.nav.company,
      icon: Building2,
      active: pathname.startsWith("/fiduciaries"),
    },
    { href: "/scanner", label: t.nav.scanner, icon: FileSearch, active: pathname === "/scanner" },
    { href: "/history", label: t.nav.history, icon: History, active: pathname === "/history" },
  ];

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-[#0F2942] focus:px-4 focus:py-2 focus:text-white"
      >
        {t.skipToMain}
      </a>

      {/* Non-dismissible statutory & prototype disclosure banner */}
      <div
        role="region"
        aria-label="Prototype disclosure notice"
        className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-xs font-medium text-amber-950"
      >
        {t.prototypeBanner}
      </div>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div>
            <Link href="/" className="text-lg font-bold tracking-tight text-[#0F2942]">
              {t.appTitle}
            </Link>
            <p className="text-xs text-slate-600">{t.appSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Persistent EN / HI / MR language selector */}
            <div role="group" aria-label="Language switcher" className="inline-flex rounded-lg border border-slate-300 bg-slate-50 p-0.5">
              {LANG_OPTIONS.map((opt) => (
                <button
                  key={opt.code}
                  type="button"
                  onClick={() => handleLangChange(opt.code)}
                  aria-pressed={lang === opt.code}
                  className={`min-h-[38px] cursor-pointer rounded-md px-3 py-1 text-xs font-semibold transition ${
                    lang === opt.code
                      ? "bg-[#0F2942] text-white"
                      : "text-slate-700 hover:bg-slate-200/70"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {session ? (
              <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs">
                <span className="font-semibold text-slate-800">
                  {t.auth.signedInAs} {session.display_alias}
                </span>
                <button
                  type="button"
                  onClick={logout}
                  className="inline-flex min-h-[32px] cursor-pointer items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 font-semibold text-slate-800 hover:bg-slate-100"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  {t.auth.signOut}
                </button>
              </div>
            ) : null}
          </div>
        </div>

        <nav aria-label="Primary Citizen Navigation" className="border-t border-slate-100 bg-white">
          <div className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4 py-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={item.active ? "page" : undefined}
                  className={`inline-flex min-h-[44px] shrink-0 items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
                    item.active
                      ? "bg-[#0F2942] text-white"
                      : "text-slate-700 hover:bg-slate-100 hover:text-slate-950"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>
      </header>

      <main id="main-content" className="mx-auto max-w-6xl px-4 py-6">
        {children}
      </main>
    </div>
  );
}
