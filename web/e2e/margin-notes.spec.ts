import { expect, test } from "@playwright/test";

test("a highlight comment becomes an inline margin note", async ({
  page,
  request,
}) => {
  const created = await request.post("/api/highlights", {
    data: {
      path: "notes/atlas.md",
      quote: "Atlas Search replaced the old index",
      comment: "Margin note E2E",
      start: null,
      end: null,
    },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/note?path=notes%2Fatlas.md");
  await expect(page.locator(".margin-highlight")).toBeVisible();
  await page.locator(".margin-pin").first().click();

  await expect(page.locator(".margin-bubble")).toContainText(
    "Margin note E2E",
  );
});
