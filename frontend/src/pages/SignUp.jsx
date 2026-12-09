import { useState } from "react";
import { signup, login } from "../api";
import Captcha from "../components/Captcha";
import InstitutionPicker from "../components/InstitutionPicker";
import PasswordChecklist from "../components/PasswordChecklist";
import ThemeToggle from "../components/ThemeToggle";
import { APP_NAME } from "../config";
import { interestOptions, MAX_TAG_WORDS } from "../interests";
import { passwordIsStrong } from "../passwordRules";
import styles from "./Auth.module.css";

export default function SignUp({ goTo }) {
  const [username, setUsername] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [dob, setDob] = useState("");
  const [institution, setInstitution] = useState(null);
  const [captchaKey, setCaptchaKey] = useState(0);
  const [zipcode, setZipcode] = useState("");
  const [location, setLocation] = useState(null);
  const [isPrimary, setIsPrimary] = useState(true);
  const [agreedToTerms, setAgreedToTerms] = useState(false);

  function useLocation() {
    if (!navigator.geolocation) {
      setError("Browser location unavailable; enter a zipcode.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocation({
          latitude_approx: Number(coords.latitude.toFixed(2)),
          longitude_approx: Number(coords.longitude.toFixed(2)),
        });
        setError("");
      },
      () => setError("Location unavailable or denied; enter a zipcode."),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [aboutText, setAboutText] = useState("");
  const [interests, setInterests] = useState([]);
  const [error, setError] = useState("");

  function toggleInterest(name) {
    if (interests.includes(name)) {
      setInterests(interests.filter((i) => i !== name));
    } else {
      setInterests([...interests, name]);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    const captcha = new FormData(e.currentTarget).get("captcha");

    if (!institution || !captcha) {
      setError("Select an institution and complete the CAPTCHA");
      return;
    }
    if (!agreedToTerms) {
      setError("You must agree to the Terms of Service and Privacy Policy.");
      return;
    }
    // GUYS!!! this is not enough btw, backend needs to check all this too
    // NEVER TRUST USER INPUTTTTTTTTT
    if (username.length < 5 || username.length > 30) {
      setError("Username must be between 5 and 30 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (!passwordIsStrong(password)) {
      setError("Password does not meet all the rules below the password box.");
      return;
    }

    if (!location && !/^\d{5}(-\d{4})?$/.test(zipcode)) {
      setError(
        "Zipcode must be 5 digits (e.g. 67260), or 9 digits with extension (e.g. 67260-1234).",
      );
      return;
    }

    const [birthYear, birthMonth, birthDay] = dob.split("-").map(Number);

    const today = new Date();
    let age = today.getFullYear() - birthYear;

    const birthdayNotReached =
      today.getMonth() + 1 < birthMonth ||
      (today.getMonth() + 1 === birthMonth && today.getDate() < birthDay);

    if (birthdayNotReached) {
      age -= 1;
    }

    if (age < 14) {
      setError("You must be at least 14 years old to sign up.");
      return;
    }

    // the text is optional but a text with only a few words would be saved like a tag
    const text = aboutText.trim();
    if (text !== "" && text.split(" ").length <= MAX_TAG_WORDS) {
      setError(
        "Write a bit more about what you like, a full sentence works best.",
      );
      return;
    }

    // the text goes first, then the tags (same as the profile page)
    let interestList = [];
    if (text !== "") {
      interestList.push(text);
    }
    interestList = interestList.concat(interests);

    setError("");

    try {
      await signup({
        username: username,
        first_name: firstName,
        last_name: lastName,
        dob: dob,
        zipcode: zipcode || null,
        ...(location ?? {}),
        is_primary: isPrimary,
        accepted_terms: agreedToTerms,
        password: password,
        interests: interestList,
        ...institution,
        captcha,
      });
    } catch (err) {
      setError(err.message);
      setCaptchaKey((value) => value + 1);
      return;
    }

    try {
      await login(username, password);
      goTo("verification");
    } catch {
      localStorage.setItem(
        "loginNotice",
        "Your account was created. Please log in to continue verification.",
      );
      goTo("login");
    }
  }

  // each tag is a button that turns yellow when picked
  let interestButtons = [];
  for (let i = 0; i < interestOptions.length; i++) {
    let name = interestOptions[i];
    let picked = interests.includes(name);
    interestButtons.push(
      <button
        key={name}
        type="button"
        onClick={() => toggleInterest(name)}
        className={picked ? styles.pill + " " + styles.pillPicked : styles.pill}
      >
        {name}
      </button>,
    );
  }

  return (
    <div className={styles.page}>
      <div className={styles.themeCorner}>
        <ThemeToggle />
      </div>
      <div className={styles.card}>
        <h2 className={styles.title}>Create account</h2>
        <p className={styles.subtitle}>Join {APP_NAME}</p>

        {error && <p className={styles.error}>{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            className={styles.input}
            type="text"
            name="username"
            placeholder="Username"
            value={username}
            minLength={5}
            maxLength={30}
            pattern={String.raw`[A-Za-z0-9_,@!\-]+`}
            title="5-30 characters. Accepted: letters, digits, _, comma, -, @, !"
            onChange={(e) => setUsername(e.target.value)}
            required
          />

          <div className={styles.nameRow}>
            <input
              className={styles.input}
              type="text"
              name="first_name"
              placeholder="First name"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              required
            />
            <input
              className={styles.input}
              type="text"
              name="last_name"
              placeholder="Last name"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              required
            />
          </div>

          <InstitutionPicker onChange={setInstitution} />
          <label>
            <input
              type="checkbox"
              checked={!isPrimary}
              onChange={(event) => setIsPrimary(!event.target.checked)}
            />
            This is not my primary institution
          </label>

          <p className={styles.label}>Date of birth</p>
          <input
            className={styles.input}
            type="date"
            aria-label="Date of birth"
            name="dob"
            value={dob}
            onChange={(e) => setDob(e.target.value)}
            required
          />

          <input
            className={styles.input}
            type="text"
            name="zipcode"
            placeholder="Zipcode (e.g. 67260)"
            value={zipcode}
            onChange={(e) => setZipcode(e.target.value)}
            required={!location}
          />

          <button type="button" onClick={useLocation}>
            Use approximate browser location instead
          </button>
          {location && (
            <p>Approximate location captured. Zipcode is optional.</p>
          )}

          <input
            className={styles.input}
            type="password"
            name="password"
            autoComplete="new-password"
            placeholder="Password"
            minLength={8}
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <PasswordChecklist password={password} />

          <input
            className={styles.input}
            type="password"
            name="confirmPassword"
            autoComplete="new-password"
            placeholder="Confirm password"
            minLength={8}
            maxLength={128}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
          />

          <p className={styles.label}>
            What do you like to do, get involved in or explore?
          </p>
          <textarea
            className={styles.input + " " + styles.textarea}
            placeholder="I like going to concerts and hackathons, and I want to join a club about..."
            value={aboutText}
            onChange={(e) => setAboutText(e.target.value)}
          />

          <p className={styles.label}>Pick some tags too</p>
          <div className={styles.pills}>{interestButtons}</div>
          <label>
            <input
              type="checkbox"
              name="accepted_terms"
              checked={agreedToTerms}
              onChange={(e) => setAgreedToTerms(e.target.checked)}
              required
            />{" "}
            I agree to the{" "}
            <a href="/terms" target="_blank" rel="noopener noreferrer">
              Terms of Service and Privacy Policy
            </a>
          </label>
          <Captcha key={captchaKey} action="signup" />

          <button type="submit" className={styles.button}>
            Create Account
          </button>
        </form>

        <p className={styles.switchText}>
          Already have an account?{" "}
          <button onClick={() => goTo("login")} className={styles.linkButton}>
            Sign in
          </button>
        </p>
      </div>
    </div>
  );
}
