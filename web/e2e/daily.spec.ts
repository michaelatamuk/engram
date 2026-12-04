import { expect, test } from "@playwright/test";

test("Today opens the daily note", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Daily note", exact: true }).click();
  await expect(page).toHaveURL(/\/note\?path=daily%2F/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});
