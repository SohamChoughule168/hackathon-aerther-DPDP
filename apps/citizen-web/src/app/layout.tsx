import type { Metadata } from "next";
import "./globals.css";
import { I18nProvider } from "@/lib/i18n";
import { SessionProvider } from "@/lib/api-client";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "AETHER '27 — Citizen-First DPDP Consent Manager (Prototype)",
  description:
    "Data-blind privacy management prototype for Indian citizens across simulated Reliance, BEST, and Tata fiduciaries.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <I18nProvider>
          <SessionProvider>
            <AppShell>{children}</AppShell>
          </SessionProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
