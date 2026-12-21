import { useEffect, useRef, type ReactNode } from "react";
import { X, Sun, Moon, ArrowUpRight } from "lucide-react";
export type Data = Record<string, any>;
export const repo = "https://github.com/ChanduEsukula/MissDesk",
  docs = repo + "/blob/feat/gemini-agentic-corrective-rag/";
export const date = (n: number) => new Date(n * 1000).toLocaleString();
export async function api(path: string, body?: Data, key?: string) {
  const r = await fetch(
    path,
    body
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(key ? { "x-eval-key": key } : {}),
          },
          body: JSON.stringify(body),
        }
      : {},
  );
  const d = await r.json();
  if (!r.ok)
    throw Error(
      typeof d.detail === "string" ? d.detail : "Request failed · " + r.status,
    );
  return d;
}
export function Brand() {
  return (
    <a className="brand" href="#home">
      <img src="/mark.svg" alt="" />
      <span>MissDesk</span>
    </a>
  );
}
export function Theme({ toggle }: { toggle: () => void }) {
  return (
    <button className="icon theme" aria-label="Switch theme" onClick={toggle}>
      <Sun />
      <Moon />
    </button>
  );
}
export function Dialog({
  title,
  close,
  children,
  drawer = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  drawer?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={drawer ? "drawer" : ""}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <article>
        <header>
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </header>
        {children}
      </article>
    </dialog>
  );
}
export function Official({ url }: { url: string }) {
  return /^https:\/\//.test(url) ? (
    <a className="btn" href={url} target="_blank" rel="noreferrer">
      Open official source <ArrowUpRight />
    </a>
  ) : null;
}
export function Metrics({ items }: { items: Data }) {
  return (
    <div className="metrics">
      {Object.entries(items).map(([k, v]) => (
        <div key={k}>
          <strong>{v ?? "—"}</strong>
          <small>{k}</small>
        </div>
      ))}
    </div>
  );
}
export const actions = [
  "create_calendar_event",
  "send_confirmation_email",
  "reschedule_appointment",
  "cancel_appointment",
  "send_chat_transcript",
];
export const risk = (name: string) =>
  actions.includes(name)
    ? "Consequential"
    : /propose|prepare/.test(name)
      ? "Proposal"
      : "Read only";
