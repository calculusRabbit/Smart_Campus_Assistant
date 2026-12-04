import { useState } from "react";
import { requestPasswordReset } from "../api";
import Captcha from "../components/Captcha";
import shockerImage from "../assets/images/wsu-shocker.png";
import styles from "./Auth.module.css";

export default function ForgotPassword({ goTo }) {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [captchaKey, setCaptchaKey] = useState(0);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();

    if (busy) return;
    setBusy(true);

    const form = new FormData(e.currentTarget);

    try {
      setError("");
      setMessage(
        await requestPasswordReset(form.get("username"), form.get("captcha")),
      );
    } catch (err) {
      setMessage("");
      setError(err.message);
    } finally {
      setCaptchaKey((value) => value + 1);
      setBusy(false);
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <img className={styles.logo} src={shockerImage} alt="WSU Shocker" />
        <h2 className={styles.title}>Reset password</h2>
        <p className={styles.subtitle}>
          We email a reset link to the verified .edu address on your account.
        </p>

        {message && <p className={styles.message}>{message}</p>}
        {error && <p className={styles.error}>{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            className={styles.input}
            name="username"
            autoComplete="username"
            autoFocus
            placeholder="Username"
            type="text"
            maxLength={30}
            required
          />
          <Captcha key={captchaKey} action="reset" />
          <button type="submit" className={styles.button} disabled={busy}>
            {busy ? "Sending..." : "Send reset link"}
          </button>
        </form>

        <p className={styles.switchText}>
          <button onClick={() => goTo("login")} className={styles.linkButton}>
            Back to log in
          </button>
        </p>
      </div>
    </div>
  );
}
