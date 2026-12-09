import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth, useMe } from "../auth";
import { Avatar } from "./bits";
import TaskDrawer from "./TaskDrawer";

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/tasks", label: "All tasks" },
  { to: "/mine", label: "My work" },
  { to: "/projects", label: "Projects" },
  { to: "/alerts", label: "Alerts" },
];

export default function Shell() {
  const me = useMe();
  const { signOut } = useAuth();
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  const openTask = Number(params.get("task")) || null;

  const alertCount = useQuery({ queryKey: ["alertCount"], queryFn: api.alertCount, refetchInterval: 60_000 });

  useEffect(() => setNavOpen(false), [location.pathname]);

  // "/" jumps to search, wherever there is one.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement).closest("input, textarea, select, [contenteditable]");
      if (e.key === "/" && !typing) {
        const search = document.querySelector<HTMLInputElement>("[data-search]");
        if (search) {
          e.preventDefault();
          search.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const closeTask = () => {
    const next = new URLSearchParams(params);
    next.delete("task");
    setParams(next, { replace: true });
  };

  return (
    <div className={`shell ${navOpen ? "nav-open" : ""}`}>
      <aside className="rail">
        <div className="rail__top">
          <span className="wordmark">
            <span className="wordmark__mark" aria-hidden>
              <i />
              <i />
              <i />
            </span>
            Docket
          </span>
          <button className="rail__toggle" onClick={() => setNavOpen((o) => !o)} aria-expanded={navOpen}>
            Menu
          </button>
        </div>
        <nav className="rail__nav" aria-label="Main">
          {NAV.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className="rail__link">
              {item.label}
              {item.to === "/alerts" && !!alertCount.data?.count && (
                <span className="badge" aria-label={`${alertCount.data.count} overdue`}>
                  {alertCount.data.count}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="rail__me">
          <Avatar user={me} size={30} />
          <div>
            <div className="rail__name">{me.name}</div>
            <div className="rail__role">{me.role === "manager" ? "Manager" : "Member"}</div>
          </div>
          <button className="rail__signout" onClick={signOut}>
            Sign out
          </button>
        </div>
      </aside>

      <main className="main">
        <Outlet />
      </main>

      {openTask && <TaskDrawer key={openTask} taskId={openTask} onClose={closeTask} />}
    </div>
  );
}
