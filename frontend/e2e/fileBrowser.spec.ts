import { expect, type Locator, type Page, test } from "@playwright/test";
import { ACCESS_TOKEN } from "./endToEndServer";

/** Folder holding far more files than fit in the dialog. */
const LARGE_FOLDER = { path: "/large", files: 20_000 };

/** Opens the dialog; what is chosen in it is not opened, as the other tests share the server and its media list. */
async function openBrowser(page: Page): Promise<Locator> {
  await page.route("**/api/media/open", (route) => route.fulfill({ json: {} }));
  await page.goto(`/?token=${ACCESS_TOKEN}`);
  await page.getByRole("button", { name: "Add media", exact: true }).click();
  await page.getByText("Open from Server…").click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: "media", exact: true })).toBeVisible();
  return dialog;
}

test.describe("folders and files on the server", () => {
  test("the folder typed is opened, not the one listed", async ({ page }) => {
    const dialog = await openBrowser(page);
    const field = dialog.getByRole("textbox", { name: "Path on the server" });
    await field.fill(`${await field.inputValue()}/media`);
    const opening = page.waitForRequest((request) => request.url().endsWith("/api/media/open"));
    await dialog.getByRole("button", { name: "Open This Folder" }).click();
    expect((await opening).postDataJSON().paths).toEqual([expect.stringMatching(/[/\\]media$/)]);
    await expect(dialog).toBeHidden();
  });

  test("a typed folder that does not exist is refused and nothing is opened", async ({ page }) => {
    const dialog = await openBrowser(page);
    await dialog.getByRole("textbox", { name: "Path on the server" }).fill("/no/such/folder");
    await dialog.getByRole("button", { name: "Open This Folder" }).click();
    await expect(dialog.getByText(/Not a directory/)).toBeVisible();
  });

  test("the second click of a double click on a folder chooses nothing inside it", async ({ page }) => {
    const dialog = await openBrowser(page);
    await dialog.getByRole("button", { name: "media", exact: true }).click();
    const file = dialog.getByRole("button", { name: "a_first.png" });
    await file.dispatchEvent("click", { detail: 2 });
    await file.dispatchEvent("dblclick", { detail: 2 });
    await expect(file).toHaveAttribute("aria-pressed", "false");
    await expect(dialog).toBeVisible();
    await file.dblclick();
    await expect(dialog).toBeHidden();
  });

  test("only the files in view of a large folder are drawn", async ({ page }) => {
    await page.route("**/api/files?path=*", (route) =>
      route.fulfill({
        json: {
          path: LARGE_FOLDER.path,
          parent: null,
          directories: ["first", "second"],
          files: Array.from({ length: LARGE_FOLDER.files }, (_, index) => ({ name: `${index}.png`, kind: "image" })),
          unnameable_count: 1,
          shortcuts: [],
        },
      }),
    );
    const dialog = await openBrowser(page);
    await dialog.getByRole("button", { name: "media", exact: true }).click();
    await expect(dialog.getByRole("button", { name: "0.png", exact: true })).toBeVisible();
    await expect(dialog.getByText("1 entry is left out")).toBeVisible();
    expect(await dialog.locator(".list-item").count()).toBeLessThan(60);
    await dialog.locator(".list").evaluate((list) => list.scrollTo(0, list.scrollHeight));
    await expect(dialog.getByRole("button", { name: `${LARGE_FOLDER.files - 1}.png`, exact: true })).toBeVisible();
    expect(await dialog.locator(".list-item").count()).toBeLessThan(60);
  });
});
