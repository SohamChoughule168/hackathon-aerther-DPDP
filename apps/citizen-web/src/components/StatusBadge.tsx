"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Lock, Scale, ShieldAlert, SlidersHorizontal } from "lucide-react";
import type { UIClassification } from "@aether/shared-types";

export function ClassificationBadge({
  category,
  severity,
}: {
  category: UIClassification;
  severity?: string;
}) {
  if (category === "Active (Required)") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-900">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        Active (Required)
      </span>
    );
  }
  if (category === "Legal Hold") {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
        <Scale className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        Legal Hold
      </span>
    );
  }
  if (category === "Risk Flag") {
    const label = severity ? `Risk Flag: ${severity}` : "Risk Flag";
    const isHigh = severity === "HIGH" || severity === "CRITICAL";
    return (
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
          isHigh
            ? "border-red-300 bg-red-50 text-red-900"
            : "border-orange-300 bg-orange-50 text-orange-900"
        }`}
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        {label}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
      <SlidersHorizontal className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      Optional
    </span>
  );
}

export function SimulatorBadge({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-900">
      <ShieldAlert className="h-3 w-3 shrink-0" aria-hidden="true" />
      {label}
    </span>
  );
}

export function LegalGroundBadge({
  basis,
  subground,
}: {
  basis: string;
  subground: string;
}) {
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-800">
      <Lock className="h-3 w-3 shrink-0" aria-hidden="true" />
      {basis === "LEGITIMATE_USE" ? `Sec 7 (${subground.replace("SEC_", "")})` : "Sec 6 Consent"}
    </span>
  );
}
