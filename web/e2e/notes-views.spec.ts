import { expect, test } from "@playwright/test";

test("a notes view survives a reload", async ({ page }) => {
  await page.goto("/notes");
  await page.getByLabel("Filter notes by property").fill("status=active");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page).toHaveURL(/where=status%3Dactive/);

  await page.getByText("Views and layout").click();
  await page.getByLabel("Saved view name").fill("active");
  await page.getByRole("button", { name: "Save view" }).click();

  await page.reload();
  await page.getByText("Views and layout").click();
  await page.getByLabel("Saved views").selectOption("active");
  await expect(page.getByLabel("Filter notes by property")).toHaveValue(
    "status=active",
  );

  await page.getByLabel("Notes layout").selectOption("board");
  await page.getByLabel("Saved view name").fill("board");
  await page.getByRole("button", { name: "Save view" }).click();
  await page.reload();
  await page.getByText("Views and layout").click();
  await page.getByLabel("Saved views").selectOption("board");
  await expect(page.getByLabel("Notes layout")).toHaveValue("board");
});
