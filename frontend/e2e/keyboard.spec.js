import { test, expect } from "@playwright/test";
import { login, openFromMenu, PASSWORD, VERIFIED } from "./helpers";

// these tests only use the keyboard (Tab and Enter), no mouse clicks

test("login page goes username, password, button with Tab", async ({
  page,
}) => {
  await page.goto("/login");

  // the username box has focus when the page opens
  await expect(page.getByPlaceholder("Username")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByPlaceholder("Password")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Log In" })).toBeFocused();
});

test("you can log in with only the keyboard", async ({ page }) => {
  await page.goto("/login");

  await page.keyboard.type(VERIFIED);
  await page.keyboard.press("Tab");
  await page.keyboard.type(PASSWORD);
  await page.keyboard.press("Enter");

  await expect(page).toHaveURL("/dashboard");
});

test("the menu opens and works with the keyboard", async ({ page }) => {
  await login(page);

  const menuButton = page.locator("nav button[aria-expanded]");
  await menuButton.focus();
  await page.keyboard.press("Enter");
  await expect(menuButton).toHaveAttribute("aria-expanded", "true");

  // Tab goes from the menu button to the first link
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("button", { name: "Dashboard", exact: true }),
  ).toBeFocused();

  // Enter opens a page
  await page.getByRole("button", { name: "Reviews", exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL("/reviews");
});

test("the dropdown still works after going to another page", async ({
  page,
}) => {
  await login(page);
  await openFromMenu(page, "Reviews");

  const menuButton = page.locator("nav button[aria-expanded]");
  await menuButton.focus();
  await page.keyboard.press("Space");
  await expect(menuButton).toHaveAttribute("aria-expanded", "true");
});
