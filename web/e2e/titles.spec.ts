import { expect, test } from "@playwright/test";

test("the tab title follows the route", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("Digest — engram");

  await page.goto("/note?path=notes%2Fatlas.md");
  await expect(page).toHaveTitle("atlas — engram");

  await page.goto("/search?q=atlas");
  await expect(page).toHaveTitle("Search: atlas — engram");

  await page.goto("/settings");
  await expect(page).toHaveTitle("Settings — engram");
});

test("the search page has only one search field", async ({ page }) => {
  await page.goto("/search?q=atlas");
  await expect(page.getByLabel("Search your vault")).toBeVisible();
  await expect(page.getByRole("button", { name: "Search Ctrl K" })).toHaveCount(0);
});

test("the header opens the command palette", async ({ page }) => {
  await page.goto("/notes");
  await page
    .getByRole("button", { name: "Search Ctrl K" })
    .click();
  await page
    .getByRole("textbox", { name: "Command palette" })
    .fill("atlas");
  await page
    .getByRole("option", { name: "Atlas notes/atlas.md" })
    .click();
  await expect(page).toHaveURL(/\/note\?path=notes%2Fatlas.md/);
  await expect(page.getByRole("heading", { name: "Atlas" })).toBeVisible();
});

test("the header shows only the engram mark", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator(".brand-icon")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "engram — go to digest" }),
  ).toBeVisible();
  await expect(page.locator(".brand")).toHaveCount(0);
});
