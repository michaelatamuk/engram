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
  await expect(page.getByLabel("Search from anywhere")).toHaveCount(0);
});

test("the header searches from anywhere", async ({ page }) => {
  await page.goto("/notes");
  await page.getByLabel("Search from anywhere").fill("atlas");
  await page.getByLabel("Search from anywhere").press("Enter");
  await expect(page).toHaveURL(/\/search\?q=atlas/);
  await expect(page.getByRole("heading", { name: "Search" })).toBeVisible();
});

test("the header shows only the engram mark", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator(".brand-icon")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "engram — go to digest" }),
  ).toBeVisible();
  await expect(page.locator(".brand")).toHaveCount(0);
});
