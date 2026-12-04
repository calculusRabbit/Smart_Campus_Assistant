import { test, expect } from "@playwright/test";
import { login, openFromMenu } from "./helpers";

// the backend does not allow the same professor, date and time twice,
// so every run picks a random day in the next year and a random time
function randomSlot() {
  const day = new Date();
  day.setDate(day.getDate() + 7 + Math.floor(Math.random() * 365));
  const hour = String(Math.floor(Math.random() * 24)).padStart(2, "0");
  const minute = String(Math.floor(Math.random() * 60)).padStart(2, "0");
  return { date: day.toISOString().slice(0, 10), time: hour + ":" + minute };
}

test("request an appointment and see it in my appointments", async ({
  page,
}) => {
  await login(page);
  await openFromMenu(page, "Appointments");
  await expect(page).toHaveURL("/appointments");

  // each run adds one real request to the database, so the reason is unique
  const reason = "e2e test " + Date.now();

  // index 0 is "Choose a professor", so 1 is the first real professor
  const slot = randomSlot();
  await page.getByLabel("Select Professor").selectOption({ index: 1 });
  await page.getByLabel("Appointment Date").fill(slot.date);
  await page.getByLabel("Preferred Time").fill(slot.time);
  await page.getByLabel("Reason for Appointment").fill(reason);
  await page
    .getByRole("button", { name: "Submit Appointment Request" })
    .click();

  await expect(page.getByText("Appointment Request Submitted!")).toBeVisible();
  // the new request shows up in the history below with its reason
  await expect(page.getByText(reason)).toBeVisible();
});

test("the appointment form does not send when it is empty", async ({
  page,
}) => {
  await login(page);
  await openFromMenu(page, "Appointments");

  // count the requests the page sends to the backend
  let posts = 0;
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().includes("/appointments")
    ) {
      posts++;
    }
  });

  await page
    .getByRole("button", { name: "Submit Appointment Request" })
    .click();

  // the browser stops the empty form, so nothing is sent
  await expect(page).toHaveURL("/appointments");
  await page.waitForTimeout(500);
  expect(posts).toBe(0);
});
