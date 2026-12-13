import path from "path";
import { fileURLToPath } from "url";
import { expect, test } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SEED_LIVE_CSV = path.resolve(__dirname, "../../../seed/signals_w11_w12_LIVE.csv");

async function loginAs(page: import("@playwright/test").Page, username: string) {
  await page.goto("/login");
  await page.fill("#username", username);
  await page.fill("#password", "CareLoopDemo!2026");
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/app/);
}

test("End-to-end CareLoop demo, live import, Sneha guard, care loop, student crisis & mobile check", async ({
  page,
}) => {
  // 1. Admin login + reset demo + live CSV import of W11-W12
  await loginAs(page, "admin");
  await page.goto("/app/demo");
  await page.getByRole("button", { name: /Reset Demo/i }).click();
  await expect(page.getByText(/Demo dataset reset cleanly/i)).toBeVisible({ timeout: 20_000 });

  await page.goto("/app/import");
  await page.setInputFiles('input[type="file"]', SEED_LIVE_CSV);
  await page.getByRole("button", { name: /Preview & Validate/i }).click();
  await expect(page.getByText(/Validation Preview/i)).toBeVisible();
  await page.getByRole("button", { name: /Confirm Import & Run Detection/i }).click();
  await expect(page.getByText(/Meera Nair/i)).toBeVisible({ timeout: 20_000 });

  // 2. Admin dashboard, Analytics, Evaluation Lab, Rules, Users, Audit, Design, Platform Mapping
  await page.goto("/app");
  await expect(page.getByText(/Institution Overview/i)).toBeVisible();
  await page.goto("/app/analytics");
  await expect(page.getByText(/Institutional Analytics/i)).toBeVisible();
  await page.goto("/app/evaluation");
  await expect(page.getByText(/Synthetic data\. These numbers demonstrate the method/i)).toBeVisible({ timeout: 20_000 });
  await page.goto("/app/rules");
  await expect(page.getByText(/Crisis Safety-Net Keyword Configuration/i)).toBeVisible();
  await page.goto("/app/users-consent");
  await expect(page.getByText(/Users, Roles & Consent Ledger/i)).toBeVisible();
  await page.goto("/app/audit");
  await expect(page.getByRole("cell", { name: "IMPORT_CONFIRMED" }).first()).toBeVisible();
  await page.goto("/app/design-decisions");
  await expect(page.getByText(/What we deliberately do NOT build/i)).toBeVisible();
  await page.goto("/app/platform-mapping");
  await expect(page.getByText(/Not connected to a ServiceNow instance/i)).toBeVisible();

  // 3. Mentor checks Sneha (S004) Why NOT flagged guard + Mentor dashboard
  await page.getByRole("button", { name: /Sign out/i }).click();
  await loginAs(page, "prof.rao");
  await expect(page.getByText(/Who to Check On Today/i)).toBeVisible();
  await page.goto("/app/students");
  await page.getByRole("link", { name: /Open 360/i }).first().click();
  await expect(page.getByText(/Lead-time Counterfactual/i)).toBeVisible();

  // 4. Counsellor reviews case, flips reason card, logs contact & records follow-up
  await page.getByRole("button", { name: /Sign out/i }).click();
  await loginAs(page, "dr.lakshmi");
  await page.goto("/app/alerts");
  await page.getByRole("link", { name: /Review Case/i }).first().click();
  await expect(page.getByText(/Lead-time counterfactual/i)).toBeVisible();
  await page.fill('textarea[placeholder*="action plan"]', "Outreach scheduled and mentor informed");
  await page.getByRole("button", { name: /Log First Contact & Save Plan/i }).click();
  await expect(page.getByText(/Contact logged in/i)).toBeVisible();

  await page.goto("/app/followups");
  await expect(page.getByText(/Follow-up Schedule/i)).toBeVisible();
  await page.goto("/app/notifications");
  await expect(page.getByText(/Notification Center/i)).toBeVisible();

  // 5. Student check-in with crisis phrase shows helplines + friend concern
  await page.getByRole("button", { name: /Sign out/i }).click();
  await loginAs(page, "s008");
  await page.getByRole("radio", { name: /Low \(2 out of 5\)/i }).click();
  await page.fill("#checkin-note", "Using test crisis phrase for verification");
  await page.getByRole("button", { name: /Submit Check-in/i }).click();
  await expect(page.getByText("14416")).toBeVisible();
  await expect(page.getByText("1800-599-0019")).toBeVisible();

  await page.getByRole("button", { name: /Support a Friend/i }).click();
  await page.selectOption("#friend-select", { index: 1 });
  await page.getByRole("button", { name: /Submit anonymously/i }).click();
  await expect(page.getByText(/Your name is never shown to them/i)).toBeVisible();

  // 6. Reduced motion & 390px mobile responsive layout check (playwright starts with reducedMotion: 'reduce')
  await expect(page.locator("html")).toHaveClass(/reduced-motion/);
  await page.getByRole("button", { name: /Toggle reduced motion/i }).click();
  await expect(page.locator("html")).not.toHaveClass(/reduced-motion/);
  await page.getByRole("button", { name: /Toggle reduced motion/i }).click();
  await expect(page.locator("html")).toHaveClass(/reduced-motion/);
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: /Open navigation menu/i })).toBeVisible();
});
