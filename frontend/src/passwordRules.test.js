import { describe, expect, test } from "vitest";
import { passwordIsStrong, passwordRules } from "./passwordRules";

// which rules are done, like ["An uppercase letter", "A number"]
function done(password) {
  return passwordRules(password)
    .filter((rule) => rule.ok)
    .map((rule) => rule.text);
}

describe("passwordRules", () => {
  test("empty password has nothing done", () => {
    expect(done("")).toEqual([]);
  });

  test("Ky has only the uppercase and lowercase letters", () => {
    expect(done("Ky")).toEqual(["An uppercase letter", "A lowercase letter"]);
  });

  test("8 characters is long enough, 7 is not", () => {
    expect(done("abcdefgh")).toContain("At least 8 characters");
    expect(done("abcdefg")).not.toContain("At least 8 characters");
  });

  test("a number counts", () => {
    expect(done("a1")).toContain("A number");
  });

  test("special characters count, including the space", () => {
    for (const special of ["!", "@", "_", "-", "~", " "]) {
      expect(done("a" + special)).toContain("A special character");
    }
  });

  test("letters and numbers are not special", () => {
    expect(done("aB1")).not.toContain("A special character");
  });
});

describe("passwordIsStrong", () => {
  test("is true when all five rules are done", () => {
    expect(passwordIsStrong("Campus_2026!")).toBe(true);
  });

  test("is false when one rule is missing", () => {
    expect(passwordIsStrong("campus_2026!")).toBe(false); // no uppercase
    expect(passwordIsStrong("Campus_Pass!")).toBe(false); // no number
    expect(passwordIsStrong("Campus2026ab")).toBe(false); // no special
    expect(passwordIsStrong("Cam_20!")).toBe(false); // too short
  });
});
