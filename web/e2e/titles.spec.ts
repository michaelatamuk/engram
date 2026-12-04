import { expect, test } from "@playwright/test";

test("the tab title follows the route", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("Today — engram");

  await page.goto("/note?path=notes%2Fatlas.md");
  await expect(page).toHaveTitle("atlas — engram");

  await page.goto("/search?q=atlas");
  await expect(page).toHaveTitle("Search: atlas — engram");

  await page.goto("/settings");
  await expect(page).toHaveTitle("Settings — engram");
});

test("the search page has one search field in the header", async ({
  page,
}) => {
  await page.goto("/search?q=atlas");
  await expect(
    page.getByRole("textbox", { name: "Search engram" }),
  ).toHaveCount(1);
  await expect(page.getByLabel("Search engram")).toHaveValue("atlas");
});

test("the header search opens results", async ({ page }) => {
  await page.goto("/notes");
  await page.getByLabel("Search engram").fill("atlas");
  await page.getByLabel("Search engram").press("Enter");
  await expect(page).toHaveURL(/\/search\?q=atlas/);
  await expect(page.getByRole("heading", { name: "Search" })).toBeVisible();
});

test("the command palette opens with the keyboard", async ({ page }) => {
  await page.goto("/notes");
  await page.keyboard.press("Control+k");
  await page
    .getByRole("textbox", { name: "Command palette" })
    .fill("atlas");
  await page
    .getByRole("option", { name: "Atlas notes/atlas.md" })
    .click();
  await expect(page).toHaveURL(/\/note\?path=notes%2Fatlas.md/);
  await expect(page.getByRole("heading", { name: "Atlas" })).toBeVisible();
});

test("the brand mark sits next to the sidebar wordmark", async ({ page }) => {
  await page.goto("/");

  await expect(page.locator(".side-brand .brand-icon")).toBeVisible();
  await expect(page.locator(".side-brand")).toContainText("engram");
  await expect(page.locator(".top .brand-link")).toHaveCount(0);
});
