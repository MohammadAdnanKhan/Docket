import { useSearchParams } from "react-router-dom";

/** Open a task in the drawer without losing the page's other URL state (filters, page). */
export function useOpenTask() {
  const [params, setParams] = useSearchParams();
  return (id: number) => {
    const next = new URLSearchParams(params);
    next.set("task", String(id));
    setParams(next);
  };
}
