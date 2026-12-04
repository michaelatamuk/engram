import { expect, test } from "@playwright/test";

test("a notes view survives a reload", async ({ page }) => {
  await page.goto("/notes");
  await page.getByLabel("Filter property").selectOption("status");
  await page.getByLabel("Filter value").selectOption("active");
  await expect(page).toHaveURL(/where=status%3Dactive/);
  await expect(page.getByText("status = active")).toBeVisible();

  await page.locator("summary", { hasText: "Views" }).click();
  await page.getByLabel("Saved view name").fill("active");
  await page.getByRole("button", { name: "Save", exact: true }).click();

  await page.reload();
  await page.locator("summary", { hasText: "Views" }).click();
  await page.getByRole("button", { name: "active", exact: true }).click();
  await expect(page).toHaveURL(/where=status%3Dactive/);
  await expect(page.getByText("status = active")).toBeVisible();
  await page.locator("summary", { hasText: "Views" }).click();

  await page.getByLabel("Notes layout").selectOption("board");
  await page.locator("summary", { hasText: "Views" }).click();
  await page.getByLabel("Saved view name").fill("board");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.reload();
  await page.locator("summary", { hasText: "Views" }).click();
  await page.getByRole("button", { name: "board", exact: true }).click();
  await page.locator("summary", { hasText: "Views" }).click();
  await expect(page.getByLabel("Notes layout")).toHaveValue("board");
});
