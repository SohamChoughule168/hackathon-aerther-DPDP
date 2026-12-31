import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AETHER '27 — Supporting DPO / Auditor Console (Prototype)",
  description: "RBAC-restricted pseudonymous operations and webhook telemetry console.",
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div
          role="region"
          aria-label="Supporting console scope banner"
          className="border-b border-slate-300 bg-slate-900 px-4 py-2 text-center text-xs font-medium text-slate-100"
        >
          SUPPORTING DPO / AUDITOR CONSOLE (HACKATHON PROTOTYPE) · Strict RBAC · Zero Raw PII · Read-Only Audit Trail
        </div>
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
