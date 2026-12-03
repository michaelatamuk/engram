import { expect, test } from "@playwright/test";

test("a typed property can be added from Settings", async ({ page }) => {
  await page.goto("/settings");
  await expect(
    page.getByRole("heading", { name: "Typed properties" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Add property" }).click();
  await page.getByLabel("Property name").last().fill("e2e_priority");
  await page.getByLabel("Property type").last().selectOption("number");
  await page.getByLabel("Property scope").last().fill("projects");
  await page.getByRole("button", { name: "Save schema" }).click();

  await expect(
    page.locator("#main").getByText("Schema saved."),
  ).toBeVisible();
});
