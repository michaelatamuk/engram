import { expect, test } from "@playwright/test";

test("search, read, highlight, review and settings", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Digest/ })).toBeVisible();

  await page
    .getByRole("complementary", { name: "Primary" })
    .getByRole("button", { name: "Reading", exact: true })
    .click();
  await page.getByRole("link", { name: "Slow productivity" }).click();
  await expect(
    page.getByRole("heading", { name: "Slow productivity" }),
  ).toBeVisible();

  await page.locator(".reader-text").evaluate((element) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    element.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  });
  await page.keyboard.press("h");
  await page.getByLabel("Highlight comment").fill("E2E note");
  await page.getByRole("button", { name: "Highlight", exact: true }).click();
  await expect(page.getByRole("heading", { name: /Highlights \(2\)/ })).toBeVisible();

  await page
    .getByRole("complementary", { name: "Primary" })
    .getByRole("button", { name: "Review", exact: true })
    .click();
  await expect(page.locator(".review-card")).toBeVisible();
  await expect(page.getByRole("button", { name: /Remembered/ })).toBeVisible();
  await page.keyboard.press("1");
  await expect(page.getByText("Nothing due")).toBeVisible();

  await page
    .getByRole("complementary", { name: "Primary" })
    .getByRole("button", { name: "Settings", exact: true })
    .click();
  const results = page
    .locator(".setting")
    .filter({ hasText: "Results per page" })
    .locator("input");
  await results.fill("7");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Saved.")).toBeVisible();
});

test("the phone shell has a bottom bar and a working menu", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator(".bottom-nav")).toBeVisible();
  await page.getByRole("button", { name: "Menu" }).click();
  await page
    .getByRole("complementary", { name: "More pages" })
    .getByRole("button", { name: "Reading", exact: true })
    .click();
  await expect(page.getByRole("heading", { name: "Reading" })).toBeVisible();
});
