"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { LanguageCode } from "@aether/shared-types";
import enDict from "../locales/en.json";
import hiDict from "../locales/hi.json";
import mrDict from "../locales/mr.json";

type Dictionary = typeof enDict;
const DICTS: Record<LanguageCode, Dictionary> = {
  en: enDict,
  hi: hiDict,
  mr: mrDict,
};

interface I18nContextValue {
  lang: LanguageCode;
  setLang: (next: LanguageCode) => void;
  t: Dictionary;
  formatIstDate: (iso: string | null | undefined) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<LanguageCode>("en");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("aether_lang") as LanguageCode | null;
      if (saved === "en" || saved === "hi" || saved === "mr") {
        setLangState(saved);
        document.documentElement.lang = saved;
      }
    } catch {
      // ignore storage unavailable
    }
  }, []);

  const setLang = useCallback((next: LanguageCode) => {
    setLangState(next);
    document.documentElement.lang = next;
    try {
      window.localStorage.setItem("aether_lang", next);
    } catch {
      // ignore
    }
  }, []);

  const formatIstDate = useCallback((iso: string | null | undefined): string => {
    if (!iso) return "—";
    try {
      const dt = new Date(iso);
      return (
        new Intl.DateTimeFormat("en-IN", {
          timeZone: "Asia/Kolkata",
          day: "2-digit",
          month: "2-digit",
          year: "numeric",
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: false,
        }).format(dt) + " IST"
      );
    } catch {
      return iso;
    }
  }, []);

  return (
    <I18nContext.Provider value={{ lang, setLang, t: DICTS[lang], formatIstDate }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}
