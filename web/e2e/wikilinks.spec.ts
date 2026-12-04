import { expect, test } from "@playwright/test";

test("a wikilink opens the target note", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");

  await page
    .locator(".markdown")
    .getByRole("link", { name: "Slow productivity" })
    .click();

  await expect(page).toHaveURL(/path=reading%2Fslow.md/);
  await expect(page.locator(".note-body > .markdown")).toContainText(
    "Do fewer things.",
  );
});

test("hovering a wikilink shows a preview", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");

  await page
    .locator(".markdown")
    .getByRole("link", { name: "Slow productivity" })
    .hover();

  await expect(page.locator(".link-preview")).toBeVisible();
  await expect(page.locator(".link-preview")).toContainText(
    "Do fewer things",
  );
});

test("a block id becomes an anchor", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");

  await expect(page.locator('a.block-anchor[id="^quote"]')).toHaveCount(1);
});

test("an embed renders the target note", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");

  await expect(page.locator(".embed:not(.missing)")).toContainText(
    "Do fewer things.",
  );
});

test("a missing embed keeps a quoted fallback", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");

  await expect(page.locator(".embed.missing")).toContainText("Missing note");
  await expect(page.locator(".embed.missing blockquote")).toContainText(
    "![[notes/missing.md]]",
  );
});
