import { useState } from "react";
import { resetPassword } from "../api";
import shockerImage from "../assets/images/wsu-shocker.png";
import styles from "./Auth.module.css";

export default function ResetPassword({ goTo }) {
  // the token is in the URL fragment (#token=...), which browsers never send to servers
  const token =
    new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "";
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();

    if (busy) return;

    const form = new FormData(e.currentTarget);

    if (form.get("password") !== form.get("confirm")) {
      setError("Passwords do not match.");
      return;
    }

    setBusy(true);

    try {
      await resetPassword(token, form.get("password"));
      localStorage.setItem(
        "loginNotice",
        "Your password was changed. Please log in.",
      );
      goTo("login");
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <img className={styles.logo} src={shockerImage} alt="WSU Shocker" />
        <h2 className={styles.title}>Choose a new password</h2>

        {!token && (
          <p className={styles.error}>This reset link is missing its token.</p>
        )}
        {error && <p className={styles.error}>{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            className={styles.input}
            name="password"
            autoComplete="new-password"
            placeholder="New password"
            type="password"
            minLength={8}
            maxLength={128}
            required
          />
          <input
            className={styles.input}
            name="confirm"
            autoComplete="new-password"
            placeholder="Confirm new password"
            type="password"
            minLength={8}
            maxLength={128}
            required
          />
          <button
            type="submit"
            className={styles.button}
            disabled={busy || !token}
          >
            {busy ? "Saving..." : "Change password"}
          </button>
        </form>
      </div>
    </div>
  );
}
