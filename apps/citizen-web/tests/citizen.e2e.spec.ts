import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.describe("AETHER '27 Citizen Consent Manager End-to-End", () => {
  test("Full Citizen Journey: Exposure 28->16, Sec 7(a), Legal Hold, AI Scanner EN/HI/MR, & Verifiable Export", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    // 1. Open Screen 1 & verify prototype banner + Demo Sign-In
    await page.goto("/");
    await expect(page.getByText(/NOT A REGISTERED DPDP CONSENT MANAGER/i)).toBeVisible();
    await page.getByRole("button", { name: /Continue as Aarav/i }).click();

    // Verify seeded 28/100 Exposure Index and 3 simulated company cards
    await expect(page.getByRole("heading", { name: "My Data Footprint" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Why is my exposure 28/100?" })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Reliance/i })).toBeVisible();
    await expect(page.getByRole("heading", { name: /BEST/i })).toBeVisible();
    await expect(page.getByRole("heading", { name: /Tata/i })).toBeVisible();

    // Breakdown modal opens cleanly with Escape close
    await page.getByRole("button", { name: "Why is my exposure 28/100?" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toBeHidden();

    // WCAG 2.2 AA scan on Screen 1
    const axeFootprint = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag22aa"])
      .analyze();
    expect(axeFootprint.violations.filter((v) => v.impact === "critical" || v.impact === "serious")).toEqual([]);

    // 2. Navigate to Screen 2: Reliance Detail View -> One-Tap Withdraw
    await page.getByRole("link", { name: /Manage Permissions/i }).first().click();
    await expect(page).toHaveURL(/\/fiduciaries\/reliance/);
    await expect(page.getByTestId("purpose-card-JIO_TELECOM_KYC")).toContainText("Legal Hold");

    const loyaltyCard = page.getByTestId("purpose-card-RELIANCE_RETAIL_LOYALTY");
    await loyaltyCard.getByRole("button", { name: /Withdraw Consent & Stop Processing/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("button", { name: "Confirm Action" }).click();

    // Wait for async simulator ACK to transition UI state to WITHDRAWN + STOPPED + SIM-REL-...
    await expect(loyaltyCard).toContainText("WITHDRAWN", { timeout: 10_000 });
    await expect(loyaltyCard).toContainText("STOPPED", { timeout: 10_000 });
    await expect(loyaltyCard).toContainText("SIM-REL-", { timeout: 10_000 });

    // Confirm Legal Hold cannot bypass statutory retention
    await page.getByTestId("purpose-card-JIO_TELECOM_KYC").getByRole("button", { name: /Blocked by Statutory Legal Hold/i }).click();
    await page.getByRole("button", { name: "Send Erasure Request" }).click();
    await expect(page.getByTestId("company-error-alert")).toContainText("DELETION_BLOCKED_BY_LEGAL_HOLD");

    // Return to Screen 1 -> Confirm Exposure Index dropped from 28 to 16
    await page.getByRole("link", { name: /My Data Footprint/i }).first().click();
    await expect(page.getByRole("button", { name: "Why is my exposure 16/100?" })).toBeVisible();

    // 3. Switch to BEST -> Test Section 7(a) INDICATE_NON_CONSENT
    await page.getByRole("link", { name: /Manage Permissions/i }).nth(1).click();
    await expect(page).toHaveURL(/\/fiduciaries\/best/);
    const busCard = page.getByTestId("purpose-card-CHALO_BEST_BUS_PASS");
    await busCard.getByRole("button", { name: /Indicate Non-Consent/i }).click();
    await page.getByRole("button", { name: "Confirm Action" }).click();
    await expect(busCard).toContainText("NON_CONSENT_INDICATED", { timeout: 10_000 });

    // 4. Screen 3: AI Notice Scanner in Hindi + Marathi + Fail-Closed guard
    await page.getByRole("link", { name: /AI Notice Scanner/i }).click();
    await expect(page).toHaveURL(/\/scanner/);
    await expect(page.getByTestId("ai-provider-status-card")).toContainText(/External AI:\s*DISABLED/i);
    await page.getByRole("button", { name: "हिन्दी" }).click();
    await expect(page.getByRole("heading", { name: /एआई गोपनीयता नोटिस/i })).toBeVisible();
    await page.getByRole("button", { name: /सिंथेटिक टेलीकॉम डार्क-पैटर्न नोटिस/i }).click();
    await expect(page.getByText(/केवल समीक्षा ड्राफ्ट/)).toBeVisible();
    await expect(page.getByText("BUNDLED_CONSENT")).toBeVisible();
    await expect(page.getByText(/synthetic_demo_offline/i)).toBeVisible();

    // Switch back to Marathi and test History Screen 4
    await page.getByRole("button", { name: "मराठी" }).click();
    await page.getByRole("link", { name: /संमती इतिहास/i }).click();
    await expect(page).toHaveURL(/\/history/);
    await page.getByRole("button", { name: "EN" }).click();
    await expect(page.getByTestId("audit-anchor-status-card")).toContainText("SIMULATED_LOCAL");
    await page.getByRole("button", { name: /Verify Full Hash Chain/i }).click();
    await expect(page.getByText(/Chain Continuity: VERIFIED/i)).toBeVisible();
    await page.getByRole("button", { name: /Inspect Merkle Proof/i }).first().click();
    await expect(page.getByText(/Merkle Inclusion & External Anchor Proof/i)).toBeVisible();
    await page.getByRole("button", { name: "Close" }).click();

    // Verify PDF download triggers cleanly
    const [download] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Download Audit PDF" }).click(),
    ]);
    expect(download.suggestedFilename()).toMatch(/^aether-audit-.*\.pdf$/);

    // 5. Mobile Responsive Overflow Check (390x844)
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    const hasOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(hasOverflow).toBe(false);

    expect(pageErrors).toEqual([]);
    const unexpectedConsoleErrors = consoleErrors.filter(
      (e) => !e.includes("status of 401") && !e.includes("status of 422")
    );
    expect(unexpectedConsoleErrors).toEqual([]);
  });

  test("Supporting Admin Console RBAC sign-in, telemetry, and zero-PII audit view", async ({ page }) => {
    const adminUrl = process.env.ADMIN_BASE_URL || "http://127.0.0.1:3001";
    const adminPw = process.env.ADMIN_DEMO_PASSWORD || "AetherDemoAdmin!2027";
    await page.goto(adminUrl);
    await expect(page.getByText(/SUPPORTING DPO \/ AUDITOR CONSOLE/i)).toBeVisible();
    await page.getByLabel("Username").fill("dpo_admin");
    await page.getByLabel("Password").fill(adminPw);
    await page.getByRole("button", { name: "Authenticate Operator" }).click();

    await expect(page.getByRole("heading", { name: "DPO & Simulator Operations" })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/System Resilience & Dependency Health/i)).toBeVisible();
    await expect(page.getByText(/Reliance \(Jio \/ Retail Simulator\)/i)).toBeVisible();
    await expect(page.getByText(/External Audit Anchoring & WORM Checkpoints/i)).toBeVisible();
    await expect(page.getByText(/Webhook Outbox Deliveries/i)).toBeVisible();
    await expect(page.getByText(/Read-Only Pseudonymous Audit Stream/i)).toBeVisible();
  });
});
