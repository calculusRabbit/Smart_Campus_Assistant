import { describe, test, expect, vi, afterEach } from "vitest";
import { getTheme, setTheme } from "./theme";

// theme.js talks to the browser (localStorage, window), so we fake those here
function fakeBrowser(saved, computerIsDark) {
  vi.stubGlobal("localStorage", { getItem: () => saved });
  vi.stubGlobal("window", {
    matchMedia: () => ({ matches: computerIsDark }),
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("getTheme", () => {
  test("uses the theme that was saved", () => {
    fakeBrowser("colorblind", false);
    expect(getTheme()).toBe("colorblind");
  });

  test("nothing saved and the computer is dark gives dark", () => {
    fakeBrowser(null, true);
    expect(getTheme()).toBe("dark");
  });

  test("nothing saved and the computer is light gives light", () => {
    fakeBrowser(null, false);
    expect(getTheme()).toBe("light");
  });

  test("a saved value that is not a theme is ignored", () => {
    fakeBrowser("purple", true);
    expect(getTheme()).toBe("dark");
  });
});

describe("setTheme", () => {
  test("puts the theme on the html tag and saves it", () => {
    const setAttribute = vi.fn();
    const setItem = vi.fn();
    vi.stubGlobal("document", { documentElement: { setAttribute } });
    vi.stubGlobal("localStorage", { setItem });

    setTheme("dark");

    expect(setAttribute).toHaveBeenCalledWith("data-theme", "dark");
    expect(setItem).toHaveBeenCalledWith("theme", "dark");
  });
});
