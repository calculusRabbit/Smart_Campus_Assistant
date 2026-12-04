// the same rules the backend checks (auth_models.py check_new_password)
const SPECIAL = " !\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~";

export function passwordRules(password) {
  let hasSpecial = false;
  for (const letter of password) {
    if (SPECIAL.includes(letter)) {
      hasSpecial = true;
    }
  }

  return [
    { text: "At least 8 characters", ok: password.length >= 8 },
    { text: "An uppercase letter", ok: /[A-Z]/.test(password) },
    { text: "A lowercase letter", ok: /[a-z]/.test(password) },
    { text: "A number", ok: /[0-9]/.test(password) },
    { text: "A special character", ok: hasSpecial },
  ];
}

// true when every rule is met
export function passwordIsStrong(password) {
  return passwordRules(password).every((rule) => rule.ok);
}
