import { test, expect } from "@playwright/test";
import { login, openFromMenu } from "./helpers";

test("forgot password link opens the reset page and goes back", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Reset it" }).click();
  await expect(page).toHaveURL("/forgot-password");
  await expect(
    page.getByRole("heading", { name: "Reset password" }),
  ).toBeVisible();
  await expect(page.locator("altcha-widget")).toBeVisible();

  await page.getByRole("button", { name: "Back to log in" }).click();
  await expect(page).toHaveURL("/login");
});

test("reset link without a token says it is missing", async ({ page }) => {
  await page.goto("/reset-password");
  await expect(page.getByText("missing its token")).toBeVisible();
  // nothing to send, so the button stays off
  await expect(
    page.getByRole("button", { name: "Change password" }),
  ).toBeDisabled();
});

test("reset password needs both passwords to match", async ({ page }) => {
  await page.goto("/reset-password#token=not-a-real-token");
  await page
    .getByPlaceholder("New password", { exact: true })
    .fill("password-one-1");
  await page.getByPlaceholder("Confirm new password").fill("password-two-2");
  await page.getByRole("button", { name: "Change password" }).click();

  await expect(page.getByText("Passwords do not match.")).toBeVisible();
});

// this stops before anything is sent, so the seeded account keeps its password
test("change password on the profile checks the new passwords match", async ({
  page,
}) => {
  await login(page);
  await openFromMenu(page, "Profile");

  await page.getByLabel("Current password").fill("some-old-password");
  await page.getByLabel("New password", { exact: true }).fill("new-password-1");
  await page.getByLabel("Confirm new password").fill("new-password-2");
  await page.getByRole("button", { name: "Change password" }).click();

  await expect(
    page.getByRole("alert").filter({ hasText: "do not match" }),
  ).toBeVisible();
});
