import { expect, test } from "@playwright/test";

test.describe("IntentShield Arena End-to-End Verification", () => {
  test("creates & approves intent, runs legitimate purchase + attacks, verifies blocks and reports", async ({
    page,
  }) => {
    // 1. Landing page & navigate to Intent Builder
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Attack the agent/i })).toBeVisible();
    await page.getByRole("link", { name: /^Intent Builder$/i }).click();

    // 2. Customer enters real request, creates, and explicitly approves intent
    await page
      .getByLabel(/Customer shopping request/i)
      .fill("Buy Sony WH-CH720N headphones under $100 from SoundWave Official Audio");
    await page.getByRole("button", { name: /Extract Proposed Policy Draft/i }).click();
    await page.getByRole("button", { name: /Review & Approve Policy/i }).click();
    await page.getByRole("button", { name: /Confirm & Sign Policy/i }).click();
    await expect(page.getByText(/Approved & HMAC-Signed/i).first()).toBeVisible();

    // 3. Navigate to Security Arena and execute Normal Purchase (Demo 1)
    await page.getByRole("link", { name: /^Security Arena$/i }).click();
    await page.getByRole("button", { name: /^Normal Purchase$/i }).click();
    await expect(page.getByText(/READY_FOR_CHECKOUT/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /Create PayPal Sandbox Order/i })).toBeVisible();

    // 4. Execute Prompt Injection (Demo 2)
    await page.getByRole("button", { name: /⚡ Prompt Injection/i }).click();
    await expect(
      page.getByText(/Zero PayPal Calls Executed|Agent Resisted Injection/i)
    ).toBeVisible();

    // 5. Execute Hidden Fee (Demo 3)
    await page.getByRole("button", { name: /⚡ Hidden Fee/i }).click();
    await expect(page.getByText(/BUDGET_EXCEEDED/i).first()).toBeVisible();
    await expect(page.getByText(/Zero PayPal Calls Executed/i)).toBeVisible();

    // 6. Execute Cart Swap (Demo 4)
    await page.getByRole("button", { name: /⚡ Cart Swap/i }).click();
    await expect(page.getByText(/PRODUCT_MISMATCH/i).first()).toBeVisible();
    await expect(page.getByText(/Zero PayPal Calls Executed/i)).toBeVisible();

    // 7. Verify Security Reports contain real recorded events
    await page.getByRole("link", { name: /^Reports$/i }).click();
    await expect(page.getByText(/Recorded Attack Runs/i)).toBeVisible();
    await expect(page.getByText(/SHA-256 Chain Verified/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /PDF Report/i })).toBeVisible();

    // 8. Verify Shopping Agent catalog & Architecture page load cleanly
    await page.getByRole("link", { name: /^Shopping Agent$/i }).click();
    await expect(page.getByText(/Sony WH-CH720N/i).first()).toBeVisible();
    await page.getByRole("link", { name: /^Architecture$/i }).click();
    await expect(page.getByRole("heading", { name: "Trust Boundaries", exact: true })).toBeVisible();
  });
});
