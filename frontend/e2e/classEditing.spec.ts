import { expect, test } from "@playwright/test";
import { ACCESS_TOKEN } from "./endToEndServer";

test("adds classes one after another in place, and undoes a removal with the keyboard", async ({ page }) => {
  await page.goto(`/?token=${ACCESS_TOKEN}`);
  const classes = page.getByRole("tree", { name: "Classes" });
  const names = classes.getByRole("treeitem").locator(".label");
  await expect(names.first()).toBeVisible();
  const before = await names.allTextContents();
  const [first = "", ...others] = before;

  await names.first().click();
  for (const name of ["zebra", "giraffe"]) {
    await page.keyboard.press("Enter");
    const input = classes.getByRole("textbox");
    await input.fill(name);
    await input.press("Enter");
    await expect(input).toBeHidden();
  }
  await expect(names).toHaveText([first, "zebra", "giraffe", ...others]);
  await expect(classes.getByRole("treeitem", { selected: true })).toContainText("giraffe");

  const remove = page.getByRole("button", { name: "Remove the selected row" });
  await remove.click();
  await page.getByRole("dialog").getByRole("button", { name: "Remove", exact: true }).click();
  await expect(names).toHaveText([first, "zebra", ...others]);
  await page.keyboard.press("ControlOrMeta+z");
  await expect(names).toHaveText([first, "zebra", "giraffe", ...others]);

  // Leaves the classes as the other tests expect them.
  await page.keyboard.press("ControlOrMeta+z");
  await page.keyboard.press("ControlOrMeta+z");
  await expect(names).toHaveText(before);
});
