import { useEffect, useState } from "react";
import { login } from "../api";
import shockerImage from "../assets/images/wsu-shocker.png";
import styles from "./Auth.module.css";

export default function Login({ goTo }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  // the delete account popup leaves a message here
  const [notice] = useState(localStorage.getItem("loginNotice") || "");

  useEffect(() => {
    localStorage.removeItem("loginNotice");
  }, []);

  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault(); //prevent browser default form submission

    if (busy) return;
    setBusy(true);

    try {
      const user = await login(email, password);
      setError("");
      goTo(user.account_status === "open" ? "dashboard" : "verification");
    } catch (err) {
      const minutes = Math.ceil(err.retryAfter / 60);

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
      <div className={styles.card}>
        <img className={styles.logo} src={shockerImage} alt="WSU Shocker" />
        <h2 className={styles.title}>Smart Campus</h2>
        <p className={styles.subtitle}>Log in to your account</p>

        {notice && <p className={styles.message}>{notice}</p>}
        {error && <p className={styles.error}>{error}</p>}

        <form onSubmit={handleSubmit}>
          <input
            className={styles.input}
            autoComplete="username"
            autoFocus
            placeholder="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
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
          <button type="submit" className={styles.button} disabled={busy}>
            {busy ? "Logging in..." : "Log In"}
          </button>
        </form>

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
