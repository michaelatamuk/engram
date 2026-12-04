import { expect, test } from "@playwright/test";

test("the tab title follows the route", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("Digest — engram");

  await page.goto("/note?path=notes%2Fatlas.md");
  await expect(page).toHaveTitle("atlas — engram");

  await page.goto("/search?q=atlas");
  await expect(page).toHaveTitle("Search: atlas — engram");
  await expect(page.locator(".brand-page")).toHaveText("Search: atlas");

  await page.goto("/settings");
  await expect(page).toHaveTitle("Settings — engram");
});

test("the header shows the engram mark", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator(".brand-icon")).toBeVisible();
  await expect(page.locator(".brand")).toHaveText("engram");
});
