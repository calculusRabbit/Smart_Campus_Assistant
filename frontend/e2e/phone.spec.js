import { test, expect } from "@playwright/test";
import { login, openFromMenu } from "./helpers";

// these run at the size of a small phone (375 x 812), see playwright.config.js

// the page should not scroll sideways
async function fitsOnScreen(page) {
  const tooWide = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(tooWide).toBe(false);
}

test("login page fits on a phone", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Log In" })).toBeVisible();
  await fitsOnScreen(page);
});

test("sign up page fits on a phone", async ({ page }) => {
  await page.goto("/signup");
  await expect(
    page.getByRole("heading", { name: "Create account" }),
  ).toBeVisible();
  await fitsOnScreen(page);
});

test("dashboard fits on a phone", async ({ page }) => {
  await login(page);
  await expect(page).toHaveURL("/dashboard");
  await fitsOnScreen(page);
});

test("menu opens on a phone and the last link can be reached", async ({
  page,
}) => {
  await login(page);
  await page.locator("nav button[aria-expanded]").click();

  const logOut = page.getByRole("button", { name: "Log out" });
  await expect(logOut).toBeVisible();
  await fitsOnScreen(page);
});

test("group chat keeps the list and the chat side by side", async ({
  page,
}) => {
  await login(page);
  await openFromMenu(page, "Group Chat");

  // the list only shows the circles here, the chat is still next to it
  const firstGroup = page.locator("button[aria-pressed]").first();
  await expect(firstGroup).toBeVisible();
  await expect(page.getByRole("log")).toBeVisible();

  const list = await firstGroup.boundingBox();
  const chat = await page.getByRole("log").boundingBox();
  expect(chat.x).toBeGreaterThan(list.x + list.width - 1);
  await fitsOnScreen(page);
});
