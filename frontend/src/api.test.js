import { beforeEach, describe, expect, test, vi } from "vitest";

// api.js keeps the login token in a variable at the top of the file,
// so every test loads a fresh copy of it
let api;
let fakeFetch;
let events;

function reply(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers });
}

beforeEach(async () => {
  vi.resetModules();

  events = [];
  fakeFetch = vi.fn();
  vi.stubGlobal("fetch", fakeFetch);
  vi.stubGlobal("localStorage", { removeItem: () => {} });
  vi.stubGlobal("window", {
    dispatchEvent: (event) => events.push(event.type),
  });

  api = await import("./api.js");
});

describe("apiFetch errors", () => {
  test("uses the detail text from the backend", async () => {
    fakeFetch.mockResolvedValue(reply({ detail: "Wrong password" }, 400));

    await expect(api.apiFetch("/login")).rejects.toMatchObject({
      message: "Wrong password",
      status: 400,
    });
  });

  test("joins the field errors when the backend sends a list", async () => {
    const detail = [
      { loc: ["body", "username"], msg: "too short" },
      { loc: ["body", "email"], msg: "not an email" },
    ];
    fakeFetch.mockResolvedValue(reply({ detail }, 422));

    await expect(api.apiFetch("/signup")).rejects.toThrow(
      "username: too short; email: not an email",
    );
  });

  test("falls back to a plain message when the body is not json", async () => {
    fakeFetch.mockResolvedValue(new Response("oops", { status: 500 }));

    await expect(api.apiFetch("/events")).rejects.toThrow(
      "Request failed (500)",
    );
  });

  test("keeps the Retry-After seconds from a 429", async () => {
    fakeFetch.mockResolvedValue(
      reply({ detail: "slow down" }, 429, { "Retry-After": "42" }),
    );

    await expect(api.apiFetch("/login")).rejects.toMatchObject({
      status: 429,
      retryAfter: 42,
    });
  });

  test("retryAfter is 0 when the header is missing", async () => {
    fakeFetch.mockResolvedValue(reply({ detail: "nope" }, 400));

    await expect(api.apiFetch("/login")).rejects.toMatchObject({
      retryAfter: 0,
    });
  });
});

describe("restoreSession", () => {
  test("returns null when the refresh cookie is not valid", async () => {
    fakeFetch.mockResolvedValue(reply({ detail: "no" }, 401));

    expect(await api.restoreSession()).toBeNull();
    expect(api.getUser()).toBeNull();
  });

  test("returns null when the backend cannot be reached", async () => {
    fakeFetch.mockRejectedValue(new TypeError("failed to fetch"));

    expect(await api.restoreSession()).toBeNull();
  });

  test("saves the user and sends the token on the next request", async () => {
    fakeFetch.mockResolvedValueOnce(
      reply({ access_token: "abc", user: { username: "test_student2" } }),
    );

    const user = await api.restoreSession();
    expect(user.username).toBe("test_student2");
    expect(api.getUser().username).toBe("test_student2");

    fakeFetch.mockResolvedValueOnce(reply({}));
    await api.apiFetch("/me");

    const headers = fakeFetch.mock.calls[1][1].headers;
    expect(headers.get("Authorization")).toBe("Bearer abc");
  });

  test("two calls at the same time only ask the backend once", async () => {
    fakeFetch.mockResolvedValue(reply({ detail: "no" }, 401));

    await Promise.all([api.restoreSession(), api.restoreSession()]);

    expect(fakeFetch).toHaveBeenCalledTimes(1);
  });
});

describe("expired token", () => {
  // log in first so there is a token to expire
  async function loginAs(token) {
    fakeFetch.mockResolvedValueOnce(
      reply({ access_token: token, user: { username: "test_student2" } }),
    );
    await api.restoreSession();
  }

  test("gets a new token and tries the request again", async () => {
    await loginAs("old");

    fakeFetch
      .mockResolvedValueOnce(reply({ detail: "expired" }, 401)) // the request
      .mockResolvedValueOnce(
        reply({ access_token: "new", user: { username: "test_student2" } }),
      ) // the refresh
      .mockResolvedValueOnce(reply({ ok: true })); // the retry

    const response = await api.apiFetch("/me");

    expect(response.ok).toBe(true);
    const retryHeaders = fakeFetch.mock.calls[3][1].headers;
    expect(retryHeaders.get("Authorization")).toBe("Bearer new");
  });

  test("logs the user out when the refresh fails too", async () => {
    await loginAs("old");

    fakeFetch
      .mockResolvedValueOnce(reply({ detail: "expired" }, 401))
      .mockResolvedValueOnce(reply({ detail: "no" }, 401));

    await expect(api.apiFetch("/me")).rejects.toMatchObject({ status: 401 });

    expect(api.getUser()).toBeNull();
    expect(events).toContain("auth-expired");
  });

  test("a 401 while logged out does not fire auth-expired", async () => {
    fakeFetch.mockResolvedValue(reply({ detail: "Wrong password" }, 401));

    await expect(api.apiFetch("/login")).rejects.toThrow("Wrong password");

    expect(events).toEqual([]);
  });
});

describe("getCourses", () => {
  test("gives the sample courses when the backend is off", async () => {
    fakeFetch.mockRejectedValue(new TypeError("failed to fetch"));

    const courses = await api.getCourses();

    expect(courses.length).toBeGreaterThan(0);
    expect(courses[0]).toHaveProperty("code");
  });

  test("gives the courses from the backend when it is on", async () => {
    fakeFetch.mockResolvedValue(reply({ courses: [{ code: "CS 100" }] }));

    expect(await api.getCourses()).toEqual([{ code: "CS 100" }]);
  });
});
