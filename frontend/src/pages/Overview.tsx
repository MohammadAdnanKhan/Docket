import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type Dashboard } from "../api";
import { useMe } from "../auth";
import { formatDay } from "../format";
import { Avatar, ErrorNote } from "../components/bits";

function Figures({ d }: { d: Dashboard }) {
  const figures = [
    { n: d.open, label: "open", to: "/tasks?status=open" },
    { n: d.overdue, label: "overdue", to: "/tasks?overdue=true&sort=due", alarm: d.overdue > 0 },
    { n: d.due_this_week, label: "due this week", to: "/tasks?status=open&sort=due" },
    { n: d.completed_this_week, label: "finished this week", to: "/tasks?status=done" },
  ];
  return (
    <div className="figures">
      {figures.map((f) => (
        <Link key={f.label} to={f.to} className={`figure ${f.alarm ? "figure--alarm" : ""}`}>
          <span className="figure__n">{f.n}</span>
          <span className="figure__label">{f.label}</span>
        </Link>
      ))}
    </div>
  );
}

function StatusSpread({ d }: { d: Dashboard }) {
  const total = d.by_status.reduce((s, x) => s + x.count, 0) || 1;
  return (
    <section className="panel">
      <h2>Where the work sits</h2>
      <div className="spread" role="img" aria-label={d.by_status.map((s) => `${s.label} ${s.count}`).join(", ")}>
        {d.by_status.map(
          (s) =>
            s.count > 0 && (
              <span key={s.key} className={`spread__seg spread__seg--${s.key}`} style={{ flexGrow: s.count / total }} />
            ),
        )}
      </div>
      <ul className="spread__legend">
        {d.by_status.map((s) => (
          <li key={s.key}>
            <Link to={`/tasks?status=${s.key}`}>
              <span className={`status__dot status__dot--${s.key}`} />
              {s.label}
              <b>{s.count}</b>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Load({ d }: { d: Dashboard }) {
  const max = Math.max(1, ...d.by_assignee.map((a) => a.open));
  return (
    <section className="panel">
      <h2>Who's carrying what</h2>
      <p className="panel__note">Open tasks per person. The darker end of each bar is overdue.</p>
      <ul className="load">
        {d.by_assignee.map((a) => (
          <li key={a.user?.id ?? "none"}>
            <Link to={`/tasks?status=open&assignee=${a.user?.id ?? "none"}`} className="load__row">
              {a.user ? <Avatar user={a.user} size={24} /> : <span className="avatar avatar--empty" />}
              <span className="load__name">{a.user?.name ?? "Unassigned"}</span>
              <span className="load__bar" aria-hidden>
                <span style={{ width: `${(a.open / max) * 100}%` }}>
                  <i style={{ width: `${(a.overdue / Math.max(a.open, 1)) * 100}%` }} />
                </span>
              </span>
              <span className="load__n">
                {a.open}
                {a.overdue > 0 && <small>{a.overdue} late</small>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Completions({ d }: { d: Dashboard }) {
  const max = Math.max(1, ...d.completions.map((w) => w.count));
  const H = 120;
  return (
    <section className="panel">
      <h2>Finished per week</h2>
      <p className="panel__note">The last eight weeks, this week on the right.</p>
      <div className="weeks" role="img" aria-label={d.completions.map((w) => `Week of ${formatDay(w.week_start)}: ${w.count}`).join("; ")}>
        {d.completions.map((w, i) => {
          const current = i === d.completions.length - 1;
          return (
            <div key={w.week_start} className={`weeks__col ${current ? "is-current" : ""}`}>
              <span className="weeks__n">{w.count}</span>
              <span className="weeks__bar" style={{ height: Math.max(3, (w.count / max) * H) }} />
              <span className="weeks__label">{formatDay(w.week_start)}</span>
            </div>
          );
        })}
      </div>
    </section>
  );
}

export default function Overview() {
  const me = useMe();
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  const today = new Intl.DateTimeFormat(undefined, { weekday: "long", day: "numeric", month: "long" }).format(new Date());

  return (
    <div className="page">
      <header className="page__head">
        <div>
          <h1>Overview</h1>
          <p className="page__sub">
            {today}. {me.role === "manager" ? "Across every active project." : "Across the projects you're on."}
          </p>
        </div>
      </header>
      <ErrorNote error={dash.error} />
      {dash.isLoading && <p className="muted">Loading…</p>}
      {dash.data && (
        <>
          <Figures d={dash.data} />
          <StatusSpread d={dash.data} />
          <div className="split">
            <Load d={dash.data} />
            <Completions d={dash.data} />
          </div>
        </>
      )}
    </div>
  );
}
