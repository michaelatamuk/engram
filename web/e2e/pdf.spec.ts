import { expect, test } from "@playwright/test";

test("pdf canvas, text layer and highlight overlay", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });

  await page.goto("/reader?path=reading%2Fvisual.pdf");

  const canvas = page.locator(".pdf-canvas").first();
  await expect(canvas).toBeVisible({ timeout: 20_000 });

  const textLayer = page.locator(".pdf-text-layer").first();
  const spans = textLayer.locator("span");
  await expect(spans.first()).toBeAttached({ timeout: 20_000 });
  await expect(textLayer).toContainText("Atlas Search replaced the old index.");

  // Select the whole text layer, as a mouse drag would.
  await textLayer.evaluate((element) => {
    const range = document.createRange();
    range.selectNodeContents(element);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    element.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  });

  await expect(page.locator(".highlight-bar")).toBeVisible();
  await page.keyboard.press("h");
  await page.getByLabel("Highlight comment").fill("PDF e2e note");
  await page.getByRole("button", { name: "Highlight", exact: true }).click();

  await expect(page.getByRole("heading", { name: /Highlights \(1\)/ })).toBeVisible();
  await expect(page.locator(".pdf-highlight").first()).toBeVisible();

  expect(errors.filter((message) => message.includes("[pdf]"))).toEqual([]);
});

test("a failed canvas request falls back to extracted text", async ({
  page,
}) => {
  await page.route(/\/api\/file/, (route) =>
    route.fulfill({ status: 503, body: "no pdf today" }),
  );
  await page.route(/\/api\/pdf/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        path: "reading/visual.pdf",
        pages: [
          {
            page: 1,
            text: "Atlas Search replaced the old index.\nThe quick brown fox jumps over the lazy dog.\nPDF.js draws this page on a canvas.\n",
          },
        ],
      }),
    }),
  );

  await page.goto("/reader?path=reading%2Fvisual.pdf");

  await expect(
    page.getByRole("heading", { name: "Showing extracted text" }),
  ).toBeVisible({ timeout: 20_000 });
  await expect(page.locator(".pdf-fallback")).toContainText(
    "Atlas Search replaced the old index.",
  );
});
