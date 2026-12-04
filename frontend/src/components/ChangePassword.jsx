import { useState } from "react";
import { changePassword } from "../api";

export default function ChangePassword() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();

    const form = event.currentTarget;
    const data = new FormData(form);

    if (data.get("next") !== data.get("confirm")) {
      setError("New passwords do not match.");
      return;
    }

    setBusy(true);

    try {
      await changePassword(data.get("current"), data.get("next"));
      form.reset();
      setError("");
      setMessage(
        "Password changed successfully. Your other devices were signed out.",
      );
    } catch (err) {
      setMessage("");
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>Change password</h2>

      {message && <p role="status">{message}</p>}
      {error && <p role="alert">{error}</p>}

      <form onSubmit={handleSubmit}>
        <label>
          Current password
          <input
            type="password"
            name="current"
            autoComplete="current-password"
            maxLength={128}
            required
          />
        </label>
        <label>
          New password
          <input
            type="password"
            name="next"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            required
          />
        </label>
        <label>
          Confirm new password
          <input
            type="password"
            name="confirm"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            required
          />
        </label>

        <button type="submit" disabled={busy}>
          Change password
        </button>
      </form>
    </section>
  );
}
