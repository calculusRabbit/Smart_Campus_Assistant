import { useEffect, useState } from "react";
import { login } from "../api";
import Captcha from "../components/Captcha";
//import shockerImage from "../assets/images/wsu-shocker.png";
import ThemeToggle from "../components/ThemeToggle";
import { APP_NAME } from "../config";
import styles from "./Auth.module.css";

export default function Login({ goTo }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  // the delete account popup leaves a message here
  const [notice] = useState(localStorage.getItem("loginNotice") || "");

  useEffect(() => {
    localStorage.removeItem("loginNotice");
  }, []);

  const [busy, setBusy] = useState(false);
  const [needCaptcha, setNeedCaptcha] = useState(false);
  const [captchaKey, setCaptchaKey] = useState(0);

  async function handleSubmit(e) {
    e.preventDefault(); //prevent browser default form submission

    if (busy) return;
    setBusy(true);

    // null until the server has asked for a CAPTCHA (the widget isn't rendered before that)
    const captcha = new FormData(e.currentTarget).get("captcha");

    try {
      const user = await login(username, password, captcha);
      setError("");
      goTo(user.account_status === "open" ? "dashboard" : "verification");
    } catch (err) {
      const minutes = Math.ceil(err.retryAfter / 60);

      // 428 = too many failed attempts, solve a CAPTCHA to continue
      if (err.status === 428) setNeedCaptcha(true);
      setCaptchaKey((value) => value + 1);

      setError(
        err.status === 429 && minutes > 0
          ? `${err.message} (try again in about ${minutes} min)`
          : err.message,
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className={styles.page}>
      <div className={styles.themeCorner}>
        <ThemeToggle />
      </div>
      <div className={styles.card}>
        <h2 className={styles.title}>{APP_NAME}</h2>
        <p className={styles.subtitle}>Log in to your account</p>

        {notice && <p className={styles.message}>{notice}</p>}
        {error && <p className={styles.error}>{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            className={styles.input}
            autoComplete="username"
            autoFocus
            placeholder="Username"
            type="text"
            value={username}
            maxLength={30}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          <input
            className={styles.input}
            autoComplete="current-password"
            placeholder="Password"
            type="password"
            value={password}
            minLength={8}
            maxLength={128}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          {needCaptcha && <Captcha key={captchaKey} action="login" />}
          <button type="submit" className={styles.button} disabled={busy}>
            {busy ? "Logging in..." : "Log In"}
          </button>
        </form>

        <p className={styles.switchText}>
          Forgot your password?{" "}
          <button onClick={() => goTo("forgot")} className={styles.linkButton}>
            Reset it
          </button>
        </p>

        <p className={styles.switchText}>
          Don't have an account?{" "}
          <button onClick={() => goTo("signup")} className={styles.linkButton}>
            Register
          </button>
        </p>
      </div>
    </div>
  );
}
