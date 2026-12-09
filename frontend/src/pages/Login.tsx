import { useState } from "react";
import { useAuth } from "../auth";
import { ErrorNote } from "../components/bits";

// Demo accounts are shown on purpose: this build is a review demo, and the same
// credentials are listed in SUBMISSION.md.
const DEMO = [
  { label: "Manager", email: "sarah@example.com" },
  { label: "Member", email: "tom@example.com" },
];
const DEMO_PASSWORD = "docket-demo";

export default function Login() {
  const { signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <div className="login__art" aria-hidden>
        <span className="wordmark wordmark--big">
          <span className="wordmark__mark">
            <i />
            <i />
            <i />
          </span>
          Docket
        </span>
        <ol className="login__track">
          <li>Backlog</li>
          <li>In Progress</li>
          <li className="is-here">In Review</li>
          <li>Done</li>
        </ol>
        <p className="login__line">Every client project, every deadline, one list.</p>
      </div>

      <form className="login__form" onSubmit={submit}>
        <h1>Sign in</h1>
        <label className="field">
          <span>Email</span>
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label className="field">
          <span>Password</span>
          <input
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        <ErrorNote error={error} />
        <button className="btn btn--ink btn--block" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>

        <div className="demo">
          <p className="muted">Try a demo account</p>
          {DEMO.map((d) => (
            <button
              key={d.email}
              type="button"
              className="demo__acct"
              onClick={() => {
                setEmail(d.email);
                setPassword(DEMO_PASSWORD);
              }}
            >
              <b>{d.label}</b>
              <span>{d.email}</span>
            </button>
          ))}
        </div>
      </form>
    </div>
  );
}
