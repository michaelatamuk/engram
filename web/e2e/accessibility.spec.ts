import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];

async function expectNoSeriousViolations(page: Page, view: string) {
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const blocking = results.violations.filter(
    (violation) =>
      violation.impact === "serious" || violation.impact === "critical",
  );

  const summary = blocking.map((violation) => ({
    id: violation.id,
    impact: violation.impact,
    help: violation.help,
    targets: violation.nodes.map((node) => node.target.join(" ")),
  }));

  expect(
    summary,
    `${view} has serious or critical accessibility violations`,
  ).toEqual([]);
}

test.describe("accessibility", () => {
  test("Digest has no serious violations", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Digest/ })).toBeVisible();
    await expectNoSeriousViolations(page, "Digest");
  });

  test("Reader has no serious violations", async ({ page }) => {
    await page.goto(`/reader?path=${encodeURIComponent("reading/slow.md")}`);
    await expect(
      page.getByRole("heading", { name: "Slow productivity" }),
    ).toBeVisible();
    await expectNoSeriousViolations(page, "Reader");
  });

  test("Review has no serious violations", async ({ page }) => {
    await page.goto("/review");
    await expect(page.getByRole("heading", { name: "Review" })).toBeVisible();
    await expect(
      page.getByRole("button", { name: /Remembered/ }),
    ).toBeVisible();
    await expectNoSeriousViolations(page, "Review");
  });

  test("Search has no serious violations", async ({ page }) => {
    await page.goto("/search?q=atlas");
    await expect(page.getByRole("heading", { name: "Search" })).toBeVisible();
    await expect(page.locator(".hit").first()).toBeVisible();
    await expectNoSeriousViolations(page, "Search");
  });

  test("Capture has no serious violations", async ({ page }) => {
    await page.goto("/capture");
    await expect(
      page.getByRole("dialog", { name: "Quick capture" }),
    ).toBeVisible();
    await expectNoSeriousViolations(page, "Capture");
  });

  test("Settings has no serious violations", async ({ page }) => {
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
    await expect(page.locator(".setting").first()).toBeVisible();
    await expectNoSeriousViolations(page, "Settings");
  });
});
