import { expect, test } from "@playwright/test";

test("Ask sends the CSRF token on the stream", async ({ page }) => {
  let token = "";
  await page.route("**/api/ask/stream", async (route) => {
    token = route.request().headers()["x-csrf-token"] ?? "";
    await route.fulfill({
      status: 200,
      contentType: "application/x-ndjson",
      body: '{"type":"delta","text":"Hello"}\n{"type":"sources","sources":[]}\n',
    });
  });

  await page.goto("/search?q=anything");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByText("Hello")).toBeVisible();
  expect(token).not.toBe("");
});
