import { expect, type Locator, type Page, test } from "@playwright/test";
import { ACCESS_TOKEN } from "./endToEndServer";

/** Time after which a key wrongly taken has closed what it closes. */
const SETTLING_MS = 300;

/** Presses a key as the browser reports it while an input method converts the typed text, e.g. into Japanese. */
async function pressWhileConverting(field: Locator, key: "Enter" | "Escape"): Promise<void> {
  await field.evaluate(
    (element, pressed) =>
      element.dispatchEvent(
        new KeyboardEvent("keydown", { key: pressed, isComposing: true, bubbles: true, cancelable: true }),
      ),
    key,
  );
}

async function chooseClassAction(page: Page, label: string): Promise<void> {
  await page.getByRole("button", { name: "More class actions" }).click();
  await page.getByRole("menuitem", { name: label }).click();
}

async function addClass(page: Page, name: string): Promise<void> {
  await page.getByRole("button", { name: "+ Add Class", exact: true }).click();
  await page.keyboard.type(name);
  await page.keyboard.press("Enter");
  await expect(page.getByText(name, { exact: true }).first()).toBeVisible();
}

async function nameClassSetToSave(page: Page, name: string): Promise<Locator> {
  await page.getByRole("button", { name: "Save class set" }).click();
  const dialog = page.getByRole("dialog", { name: "Save Class Set" });
  await dialog.getByRole("textbox").fill(name);
  return dialog;
}

async function saveClassSet(page: Page, name: string): Promise<void> {
  const dialog = await nameClassSetToSave(page, name);
  await dialog.getByRole("button", { name: "Save", exact: true }).click();
  // The next step needs the page to know the saved set.
  await expect(page.getByRole("combobox", { name: /^Class sets saved in/ })).toHaveValue(name);
}

test.describe("keys pressed while a text is converted", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`/?token=${ACCESS_TOKEN}`);
  });

  test("Enter leaves the entry of a class open", async ({ page }) => {
    await page.getByRole("button", { name: "+ Add Class", exact: true }).click();
    const field = page.locator("input:focus");
    await field.fill("車");
    const element = await field.elementHandle();
    await pressWhileConverting(field, "Enter");
    await page.waitForTimeout(SETTLING_MS);
    expect(await element?.evaluate((input) => input.isConnected)).toBe(true);
    await page.keyboard.press("Escape");
    await expect(page.getByText("車")).toBeHidden();
  });

  test("Enter leaves a name dialog open", async ({ page }) => {
    await page.getByRole("button", { name: "Save class set" }).click();
    const dialog = page.getByRole("dialog", { name: "Save Class Set" });
    await dialog.getByRole("textbox").fill("乗り物");
    await pressWhileConverting(dialog.getByRole("textbox"), "Enter");
    await page.waitForTimeout(SETTLING_MS);
    await expect(dialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(dialog).toBeHidden();
  });

  test("Escape keeps the classes edited as text", async ({ page }) => {
    await chooseClassAction(page, "Edit as Text…");
    const dialog = page.getByRole("dialog", { name: "Edit Classes as Text" });
    await dialog.getByRole("textbox").fill("車");
    await pressWhileConverting(dialog.getByRole("textbox"), "Escape");
    await page.waitForTimeout(SETTLING_MS);
    await expect(dialog.getByRole("textbox")).toHaveValue("車");
    const question = page.getByRole("dialog", { name: "Discard Changes" });
    await expect(question).toBeHidden();
    await page.keyboard.press("Escape");
    await question.getByRole("button", { name: "Discard" }).click();
    await expect(dialog).toBeHidden();
  });
});

test.describe("Enter opening or closing a dialog", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`/?token=${ACCESS_TOKEN}`);
  });

  test("does not press the button that opened the dialog", async ({ page }) => {
    const dialog = await nameClassSetToSave(page, "entered set");
    await page.keyboard.press("Enter");
    await page.waitForTimeout(SETTLING_MS);
    await expect(dialog).toBeHidden();
  });

  test("does not confirm that unsaved classes are discarded", async ({ page }) => {
    await saveClassSet(page, "first set");
    await addClass(page, "tram");
    await chooseClassAction(page, "Class Sets…");
    await page.getByRole("dialog").getByRole("option", { name: "first set" }).click();
    await page.keyboard.press("Enter");
    await page.waitForTimeout(SETTLING_MS);
    const confirmation = page.getByRole("dialog", { name: "Load Class Set" });
    await expect(confirmation.getByRole("button", { name: "Cancel" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(confirmation).toBeHidden();
    await page.keyboard.press("Escape");
    await expect(page.getByText("tram", { exact: true }).first()).toBeVisible();
  });

  test("does not confirm that a saved class set is replaced", async ({ page }) => {
    await saveClassSet(page, "replaced set");
    await saveClassSet(page, "other set");
    await nameClassSetToSave(page, "replaced set");
    await page.keyboard.press("Enter");
    await page.waitForTimeout(SETTLING_MS);
    const confirmation = page.getByRole("dialog", { name: "Replace Class Set" });
    await expect(confirmation.getByRole("button", { name: "Cancel" })).toBeFocused();
  });
});
