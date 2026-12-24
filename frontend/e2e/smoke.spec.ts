import { expect, test } from "@playwright/test";
import { ACCESS_TOKEN } from "./endToEndServer";

test("opens media, adds a class, infers, rejects a finding and exports", async ({ page }) => {
  await page.goto(`/?token=${ACCESS_TOKEN}`);

  await test.step("infer every open file, only when asked", async () => {
    await page.getByRole("button", { name: "Inference mode" }).click();
    const isAuto = page.getByLabel("Infer automatically");
    await isAuto.click();
    await expect(isAuto).not.toBeChecked();
    await page.getByTitle(/^Current view: the image/).selectOption({ label: "All files" });
    await page.keyboard.press("Escape");
  });

  await test.step("open the media folder on the server", async () => {
    await page.getByRole("button", { name: "Add media", exact: true }).click();
    await page.getByText("Open from Server…").click();
    await page.getByRole("button", { name: "media", exact: true }).click();
    await page.getByRole("button", { name: "Open This Folder" }).click();
    await expect(page.getByText("a_first.png").first()).toBeVisible();
    await expect(page.getByText("b_second.png").first()).toBeVisible();
    await expect(page.getByText("0/2 inferred")).toBeVisible();
  });

  await test.step("add a class", async () => {
    await page.getByRole("button", { name: "+ Add Class", exact: true }).click();
    await page.keyboard.type("bird");
    await page.keyboard.press("Enter");
    await expect(page.getByText("bird").first()).toBeVisible();
  });

  await test.step("infer", async () => {
    await page.getByTitle("Infer: all files").click();
    await expect(page.getByText("2/2 inferred")).toBeVisible();
    // The fake recognizer finds each of the 4 classes once and the first one twice on each picture.
    await expect(page.getByText("10 kept")).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "Speed" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "0 ms" })).toBeVisible();
  });

  await test.step("reject a finding", async () => {
    await page.locator(".gallery-tile").first().click();
    const bird = page.getByRole("listitem").filter({ hasText: "bird" });
    await bird.getByRole("button", { name: "Reject" }).click();
    await expect(bird.getByRole("button", { name: "Keep" })).toBeVisible();
    await expect(page.getByText("9 kept")).toBeVisible();
  });

  await test.step("export the kept findings", async () => {
    await page.getByRole("button", { name: "Export 9", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Export Images" });
    await expect(dialog.getByText("9 findings")).toBeVisible();
    await expect(dialog.getByRole("combobox").first()).toHaveValue("csv");
    await dialog.getByRole("button", { name: "Export 9", exact: true }).click();
    await expect(dialog).toBeHidden();
    const download = page.getByRole("link", { name: "Download last export" });
    await expect(download).toBeVisible();
    const archive = await page.request.get((await download.getAttribute("href")) ?? "");
    expect(archive.ok()).toBe(true);
    expect(archive.headers()["content-type"]).toBe("application/zip");
  });
});
