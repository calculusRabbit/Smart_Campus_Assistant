// reload no longer logs user out

// seeded accounts (all use the same password). make e2e sets their status first
export const PASSWORD = "Password_123";
export const VERIFIED = "test_student2"; // verified student
export const PENDING = "test_student4"; // not verified yet

// log in through the real login page (the only place that knows the steps,
// so if the login page changes we fix it here)
export async function login(page, username = VERIFIED, password = PASSWORD) {
  await page.goto("/login");
  await page.getByPlaceholder("Username").fill(username);
  await page.getByPlaceholder("Password").fill(password);
  await page.getByRole("button", { name: "Log In" }).click();
}

// open a page from the dropdown in the top bar
export async function openFromMenu(page, name) {
  await page.locator("nav button[aria-expanded]").click();
  await page.getByRole("button", { name, exact: true }).click();
}
