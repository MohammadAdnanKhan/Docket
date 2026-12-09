import { useEffect, useRef, type ReactNode } from "react";
import type { Status, User } from "../api";
import { PRIORITY_LABEL, STATUS_LABEL, daysFromToday, initials, relativeDue } from "../format";

export function StatusTag({ status }: { status: Status }) {
  return (
    <span className={`status status--${status}`}>
      <span className="status__dot" aria-hidden />
      {STATUS_LABEL[status]}
    </span>
  );
}

/** Four rising bars, like signal strength: how loudly the task is asking for attention. */
export function PriorityBars({ value, showLabel = false }: { value: number; showLabel?: boolean }) {
  return (
    <span className={`prio prio--${value}`} title={`${PRIORITY_LABEL[value]} priority`}>
      <span className="prio__bars" aria-hidden>
        {[0, 1, 2, 3].map((i) => (
          <i key={i} className={i <= value ? "on" : ""} />
        ))}
      </span>
      <span className={showLabel ? "" : "sr-only"}>{PRIORITY_LABEL[value]}</span>
    </span>
  );
}

const AVATAR_TINTS = ["#DCCFF2", "#F4DDA6", "#C3E0D8", "#DCE8C8", "#EFCADB", "#CFD8F0"];

export function Avatar({ user, size = 26 }: { user: User; size?: number }) {
  const tint = AVATAR_TINTS[user.id % AVATAR_TINTS.length];
  return (
    <span className="avatar" style={{ width: size, height: size, background: tint, fontSize: size * 0.4 }} title={user.name}>
      {initials(user.name)}
    </span>
  );
}

export function AvatarStack({ users, max = 3 }: { users: User[]; max?: number }) {
  if (users.length === 0) return <span className="muted">Unassigned</span>;
  const shown = users.slice(0, max);
  return (
    <span className="avatar-stack" aria-label={users.map((u) => u.name).join(", ")}>
      {shown.map((u) => (
        <Avatar key={u.id} user={u} size={24} />
      ))}
      {users.length > max && <span className="avatar-stack__more">+{users.length - max}</span>}
    </span>
  );
}

export function DueDate({ date, done }: { date: string | null; done?: boolean }) {
  if (!date) return <span className="muted">No date</span>;
  const days = daysFromToday(date);
  if (!done && days < 0) {
    return (
      <span className="due due--late" title={`Due ${relativeDue(date)}`}>
        {-days} d late
      </span>
    );
  }
  return <span className={`due ${!done && days <= 2 ? "due--soon" : ""}`}>{relativeDue(date)}</span>;
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p className="error-note" role="alert">
      {error instanceof Error ? error.message : String(error)}
    </p>
  );
}

export function Dialog({
  title,
  onClose,
  children,
  wide,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={`dialog ${wide ? "dialog--wide" : ""}`}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => e.target === ref.current && onClose()}
    >
      <div className="dialog__inner">
        <header className="dialog__head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            ×
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}

export function PeoplePicker({
  people,
  selected,
  onChange,
  locked = [],
}: {
  people: User[];
  selected: number[];
  onChange: (ids: number[]) => void;
  locked?: number[];
}) {
  const toggle = (id: number) =>
    onChange(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);
  return (
    <div className="picker">
      {people.map((p) => {
        const on = selected.includes(p.id);
        const isLocked = locked.includes(p.id);
        return (
          <label key={p.id} className={`picker__item ${on ? "is-on" : ""}`}>
            <input type="checkbox" checked={on} disabled={isLocked} onChange={() => toggle(p.id)} />
            <Avatar user={p} size={22} />
            <span>{p.name}</span>
            {isLocked && <span className="muted small">owner</span>}
          </label>
        );
      })}
    </div>
  );
}
