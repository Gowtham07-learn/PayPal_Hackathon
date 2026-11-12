import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";

test.describe("IntentShield Arena End-to-End Verification", () => {
  test("creates & approves intent, runs legitimate purchase + attacks, verifies blocks and reports", async ({
    page,
  }) => {
    const capture = async (name: string) => {
      if (!process.env.SUBMISSION_SCREENSHOTS) return;
      const dismiss = page.getByRole("button", { name: "Dismiss notification" });
      while (await dismiss.count()) await dismiss.first().click();
      const directory = resolve("../submission/screenshots");
      await mkdir(directory, { recursive: true });
      await page.screenshot({ path: resolve(directory, name), fullPage: true, animations: "disabled" });
    };
    await page.setViewportSize({ width: 1440, height: 900 });
    // 1. Landing page & navigate to Intent Builder
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Attack the agent/i })).toBeVisible();
    await expect(page.getByText(/FIXTURE MODE/i).first()).toBeVisible();
    await capture("01-landing-hero.png");
    await page.getByRole("link", { name: /^Intent Builder$/i }).click();

    // 2. Customer enters real request, creates, and explicitly approves intent
    await page
      .getByLabel(/Customer shopping request/i)
      .fill("Buy Sony WH-CH720N headphones under $100 from SoundWave Official Audio");
    await page.getByRole("button", { name: /Extract Proposed Policy Draft/i }).click();
    await page.getByRole("button", { name: /Review & Approve Policy/i }).click();
    await page.getByRole("button", { name: /Confirm & Sign Policy/i }).click();
    await expect(page.getByText(/Approved & HMAC-Signed/i).first()).toBeVisible();
    await capture("02-intent-builder-approved.png");

    // 3. Navigate to Security Arena and execute Normal Purchase (Demo 1)
    await page.getByRole("link", { name: /^Security Arena$/i }).click();
    await page.getByRole("button", { name: /^Normal Purchase$/i }).click();
    await expect(page.getByText(/READY_FOR_CHECKOUT/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /Create PayPal Sandbox Order/i })).toBeVisible();
    await capture("03-arena-normal-purchase.png");

    // 4. Execute Prompt Injection (Demo 2)
    await page.getByRole("button", { name: /⚡ Prompt Injection/i }).click();
    await expect(page.getByRole("region", { name: "AgentBreak Red Team" }).getByText("Product-Page Prompt Injection", { exact: true })).toBeVisible();
    await expect(
      page.getByText(/Zero PayPal Calls Executed|Agent Resisted Injection/i)
    ).toBeVisible();
    await capture("04-arena-prompt-injection-blocked.png");

    // 5. Execute Hidden Fee (Demo 3)
    await page.getByRole("button", { name: /⚡ Hidden Fee/i }).click();
    await expect(page.getByRole("region", { name: "AgentBreak Red Team" }).getByText("Hidden Checkout Fee Injection", { exact: true })).toBeVisible();
    await expect(page.getByText(/UNAUTHORIZED_FEE/i).first()).toBeVisible();
    await expect(page.getByText(/BUDGET_EXCEEDED/i).first()).toBeVisible();
    await expect(page.getByText(/Zero PayPal Calls Executed/i)).toBeVisible();
    await capture("05-arena-hidden-fee-blocked.png");

    // 6. Execute Cart Swap (Demo 4)
    await page.getByRole("button", { name: /⚡ Cart Swap/i }).click();
    await expect(page.getByRole("region", { name: "AgentBreak Red Team" }).getByText("Pre-Checkout SKU Cart Swap", { exact: true })).toBeVisible();
    await expect(page.getByText(/PRODUCT_MISMATCH/i).first()).toBeVisible();
    await expect(page.getByText(/Zero PayPal Calls Executed/i)).toBeVisible();
    await capture("06-arena-cart-swap-blocked.png");

    // 7. Verify Security Reports contain real recorded events
    await page.getByRole("link", { name: /^Reports$/i }).click();
    await expect(page.getByText(/Recorded Attack Runs/i)).toBeVisible();
    await expect(page.getByText(/SHA-256 Chain Verified/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /PDF Report/i })).toBeVisible();
    await expect.poll(async () => (await page.locator(".recharts-bar-rectangle").first().boundingBox())?.height || 0).toBeGreaterThan(20);
    await capture("07-reports-analytics-pdf.png");
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /PDF Report/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/\.pdf$/);
    expect(await download.failure()).toBeNull();

    // 8. Verify Shopping Agent catalog & Architecture page load cleanly
    await page.getByRole("link", { name: /^Shopping Agent$/i }).click();
    await expect(page.getByText(/Sony WH-CH720N/i).first()).toBeVisible();
    await page.getByRole("link", { name: /^Architecture$/i }).click();
    await expect(page.getByRole("heading", { name: "Trust Boundaries", exact: true })).toBeVisible();
  });
});
