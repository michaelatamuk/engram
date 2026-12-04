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
  await page
    .getByRole("button", { name: "Answer from notes", exact: true })
    .click();
  await expect(page.getByText("Hello")).toBeVisible();
  expect(token).not.toBe("");
});

test("an inline citation opens its source", async ({ page }) => {
  await page.route("**/api/ask/stream", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/x-ndjson",
      body:
        '{"type":"delta","text":"Hello [1]"}\n' +
        '{"type":"sources","sources":[{"n":1,"path":"notes/atlas.md",' +
        '"heading":"Atlas","start":0,"end":5}]}\n',
    });
  });

  await page.goto("/search?q=anything");
  await page
    .getByRole("button", { name: "Answer from notes", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Source 1: notes/atlas.md" })
    .click();
  await expect(page.getByRole("heading", { name: "Source" })).toBeVisible();
  await expect(page.locator(".panel mark.passage")).toBeVisible();
});
