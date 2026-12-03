import { expect, test } from "@playwright/test";

test("the bookmarklet capture prefills the modal", async ({ page }) => {
  await page.goto(
    "/capture?url=https%3A%2F%2Fexample.com%2Farticle&text=Selected%20text",
  );
  await expect(
    page.getByRole("dialog", { name: "Quick capture" }),
  ).toBeVisible();
  await expect(page.getByLabel("Capture text")).toHaveValue("Selected text");
  await expect(page.getByLabel("Capture a URL")).toHaveValue(
    "https://example.com/article",
  );
});
