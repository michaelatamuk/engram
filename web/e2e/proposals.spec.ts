import { expect, test } from "@playwright/test";

test("proposals can be generated from Settings", async ({ page }) => {
  await page.goto("/settings");
  await expect(
    page.getByRole("heading", { name: "Proposals" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Generate proposals" }).click();
  await expect(page.getByText(/merge and .* link proposals/)).toBeVisible();
});
