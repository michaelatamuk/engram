import { expect, test } from "@playwright/test";

test("focus mode hides chrome and Esc restores it", async ({ page }) => {
  await page.goto("/note?path=notes%2Fatlas.md");
  await page.getByRole("button", { name: "Focus" }).click();

  await expect(page.locator(".side")).toBeHidden();
  await expect(page.locator(".top")).toBeHidden();
  await expect(page.getByRole("heading", { name: "Atlas" })).toBeVisible();

  await page.keyboard.press("Escape");
  await expect(page.locator(".side")).toBeVisible();
  await expect(page.locator(".top")).toBeVisible();
});
