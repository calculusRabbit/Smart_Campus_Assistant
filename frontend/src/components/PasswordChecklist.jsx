import { passwordRules } from "../passwordRules";
import styles from "./PasswordChecklist.module.css";

// shows which password rules are done (green) and which are missing (red)
export default function PasswordChecklist({ password }) {
  // nothing to show until the user starts typing
  if (password === "") {
    return null;
  }

  return (
    <ul className={styles.list} aria-label="Password rules">
      {passwordRules(password).map((rule) => (
        <li key={rule.text} className={rule.ok ? styles.ok : styles.missing}>
          {/* the mark is not only color, so it works without seeing red/green */}
          <span aria-hidden="true">{rule.ok ? "✓" : "✗"}</span> {rule.text}
          <span className={styles.hidden}>
            {rule.ok ? " (done)" : " (missing)"}
          </span>
        </li>
      ))}
    </ul>
  );
}
