import { useState, useEffect, useRef } from "react";
import {
  MessagesSquare,
  MessageCircle,
  CalendarDays,
  Workflow,
  Library,
  ChartNoAxesCombined,
  ShieldCheck,
  History,
  Settings,
  BookOpen,
  Search,
  PanelLeft,
  Plus,
  Download,
  Mail,
  ArrowUp,
  Copy,
  Menu,
  GraduationCap,
  ArrowUpRight,
  FileText,
  CheckCircle2,
  LoaderCircle,
  Clock3,
} from "lucide-react";
import {
  Brand,
  Theme,
  Dialog,
  Official,
  api,
  docs,
  date,
  type Data,
} from "./shared";
import { Lab, Knowledge, Governance, Trace } from "./insights";
const pages = [
  "Assistant",
  "Conversations",
  "Appointments",
  "Agent Intelligence",
  "Knowledge Base",
  "Evaluation Lab",
  "AI Governance",
  "Activity & Audit",
  "Settings",
];
const icons = [
  MessageCircle,
  MessagesSquare,
  CalendarDays,
  Workflow,
  Library,
  ChartNoAxesCombined,
  ShieldCheck,
  History,
  Settings,
];
const slug = (i: number) =>
  [
    "assistant",
    "conversations",
    "appointments",
    "agent",
    "knowledge",
    "evaluation",
    "governance",
    "audit",
    "settings",
  ][i];
const questions = [
  "Can I take a graduate course without joining a degree program?",
  "Will my credits count toward a future master’s degree?",
  "What are the admission requirements for graduate software programs?",
  "Can I schedule an advising appointment next week?",
];
export default function Workspace(props: Data) {
  const [student, select] = useState("Chandu");
  return <Session key={student} {...props} student={student} select={select} />;
}
function Session({
  hash,
  student,
  select,
  toggle,
  status,
  kb,
  report,
  theme,
  change,
}: Data) {
  const page = Math.max(
    0,
    pages.findIndex((_, i) => slug(i) === hash),
  );
  const [day, chooseDay] = useState("");
  const [state, set] = useState<Data>({}),
    [modal, show] = useState<Data | null>(null),
    [busy, work] = useState(""),
    [notice, tell] = useState(""),
    [error, fail] = useState(""),
    [draft, write] = useState(""),
    [query, search] = useState(""),
    [mini, collapse] = useState(false),
    [mobile, menu] = useState(false),
    [offers, offer] = useState<Data[]>([]),
    [move, reschedule] = useState<Data | null>(null);
  const input = useRef<HTMLTextAreaElement>(null),
    end = useRef<HTMLDivElement>(null),
    content = useRef<HTMLElement>(null);
  const {
    profile,
    conversations = [],
    appointments = [],
    slots = [],
    messages = [],
    id,
    telemetry = {},
    emails = [],
    context,
  } = state;
  const params = "?student=" + student,
    conv = "/api/conversations/",
    pdf = conv + id + "/pdf" + params;
  function patch(d: Data) {
    set((prev) => ({ ...prev, ...d }));
  }
  async function refresh() {
    await Promise.all(
      [
        "profile",
        "conversations",
        "appointments",
        "telemetry",
        "available-slots",
      ].map(async (k) => {
        const result = await api("/api/" + k + params);
        patch(k === "telemetry" ? { telemetry: result } : result);
      }),
    );
  }
  async function load(cid?: string) {
    if (!cid)
      cid = (await api("/api/conversations" + params)).conversations[0]
        .conversation_id;
    const d = await api(conv + cid + "/messages" + params);
    patch({ messages: d.messages, id: cid });
  }
  async function task(label: string, fn: () => Promise<void>) {
    if (busy) return;
    work(label);
    tell("");
    fail("");
    show(null);
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      work("");
    }
  }
  useEffect(() => {
    task("Opening workspace", async () => {
      await load();
      await refresh();
    });
    function keys(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        search("");
        show((m) => (m ? null : { palette: true }));
      }
      if (e.key === "Escape") menu(false);
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);
  useEffect(() => {
    menu(false);
    show(null);
    content.current?.scrollTo(0, 0);
    if (page === 6 || page === 7 || page === 3)
      api("/api/telemetry" + params)
        .then((telemetry) => patch({ telemetry }))
        .catch((e) => fail(e.message));
    if (page === 2)
      api("/api/emails" + params)
        .then((d) => {
          patch(d);
          if (d.provider_blocked) fail("Appointment inbox unavailable");
        })
        .catch((e) => fail(e.message));
  }, [page]);
  useEffect(() => {
    if (!page && messages.length) end.current?.scrollIntoView({ block: "end" });
  }, [messages, page, busy]);
  useEffect(() => {
    const t = input.current;
    if (t) {
      t.style.height = "auto";
      t.style.height = t.scrollHeight + "px";
    }
  }, [draft, page]);
  function go(i: number) {
    show(null);
    menu(false);
    location.hash = slug(i);
  }
  function ask(q: string) {
    go(0);
    write(q);
    setTimeout(() => input.current?.focus(), 70);
  }
  function open(cid?: string) {
    menu(false);
    task("Loading conversation", async () => {
      if (!cid) {
        cid = (await api(conv + "new", { student })).conversation_id;
        offer([]);
      }
      write("");
      await load(cid);
      go(0);
      await refresh();
    });
  }
  function send() {
    const message = draft.trim();
    if (!message || busy || !id) return;
    task("Waiting for MissDesk", async () => {
      write("");
      patch({ messages: [...messages, { role: "user", content: message }] });
      try {
        const d = await api("/chat", { student, message, conversation_id: id });
        offer((d.offers || []).map((o: Data) => ({ ...o, cid: id })));
        await load(d.conversation_id);
      } catch (e) {
        patch({ messages });
        write(message);
        throw e;
      }
      await refresh();
    });
  }
  function approve(
    title: string,
    detail: string,
    path: string,
    body: Data = {},
  ) {
    show({
      title,
      detail,
      confirm: () =>
        task("Processing request", async () => {
          const d = await api(path, { student, ...body });
          tell(d.reply || d.status || "Request completed");
          reschedule(null);
          chooseDay("");
          if (path === "/confirm") offer([]);
          await refresh();
        }),
    });
  }
  const filtered = (s: string) => s.toLowerCase().includes(query.toLowerCase());
  const commands = [
    ...pages,
    "New conversation",
    "Switch theme",
    "Keyboard shortcuts",
    ...(id && messages.length ? ["Download PDF"] : []),
  ];
  const history = (list: Data[]) =>
    list.map((c) => (
      <button
        className="line"
        key={c.conversation_id}
        disabled={!!busy}
        onClick={() => open(c.conversation_id)}
      >
        <MessageCircle />
        <span>
          {c.title}
          <small>
            {c.conversation_id} · {date(c.updated_at)}
          </small>
        </span>
        <ArrowUpRight />
      </button>
    ));
  const proposal = offers
    .filter(
      (o) =>
        o.cid === id &&
        telemetry.pending?.some(
          (p: Data) => p.slot === o.slot && p.action_type === o.action_type,
        ),
    )
    .map((o) => (
      <article className="panel" key={o.token}>
        <label>Proposed · {o.action_type}</label>
        <h3>{o.label} CT</h3>
        <p>Admissions advising · 30 min · {status.google?.calendar_label}</p>
        <div className="row">
          <button onClick={() => go(2)}>Choose another time</button>
          <button
            disabled={!!busy}
            className="primary"
            onClick={() =>
              approve(
                o.action_type === "book"
                  ? "Confirm appointment"
                  : o.action_type === "cancel"
                    ? "Cancel appointment"
                    : "Confirm reschedule",
                o.label +
                  " CT · " +
                  o.action_type +
                  " advising appointment and process applicable notifications.",
                "/confirm",
                { token: o.token },
              )
            }
          >
            Review {o.action_type === "book" ? "appointment" : o.action_type}
          </button>
        </div>
      </article>
    ));
  const mode = status.google?.mode;
  const cite = modal?.sources?.[modal.index],
    doc = kb.documents?.find((d: Data) => d.document_id === cite?.document_id);
  const sidebar = (
    <>
      <Brand />
      <button
        className="primary"
        title="New conversation"
        disabled={!!busy}
        onClick={() => open()}
      >
        <Plus />
        <span>New conversation</span>
      </button>
      {pages.map((p, i) => {
        const Icon = icons[i];
        return (
          <div key={p}>
            {[0, 3, 6, 8].includes(i) && (
              <label>
                {i === 0
                  ? "Workspace"
                  : i === 3
                    ? "Intelligence"
                    : i === 6
                      ? "Trust & control"
                      : "System"}
              </label>
            )}
            <button
              title={p}
              className={page === i ? "selected" : ""}
              aria-current={page === i ? "page" : undefined}
              onClick={() => go(i)}
            >
              <Icon />
              <span>{p}</span>
            </button>
          </div>
        );
      })}
      <a
        className="btn"
        title="Documentation"
        href={docs + "README.md"}
        target="_blank"
        rel="noreferrer"
      >
        <BookOpen />
        <span>Documentation</span>
      </a>
      <button className="account" title="Student profile" onClick={() => go(8)}>
        <b>{student[0]}</b>
        <span>
          {student}
          <small>Demo student</small>
        </span>
      </button>
    </>
  );
  return (
    <div className={"shell " + (mini ? "mini" : "")}>
      <aside>{sidebar}</aside>
      <div className="desk">
        <header className="bar">
          <button
            className="icon desktop"
            aria-label="Collapse sidebar"
            onClick={() => collapse(!mini)}
          >
            <PanelLeft />
          </button>
          <button
            className="mobile icon"
            aria-label="Menu"
            onClick={() => menu(true)}
          >
            <Menu />
          </button>
          <strong>{pages[page]}</strong>
          <button
            className="command"
            aria-label="Search commands"
            onClick={() => {
              search("");
              show({ palette: true });
            }}
          >
            <Search />
            <span>Search &nbsp; ⌘ K</span>
          </button>
          <button className="plain" title="Governance" onClick={() => go(6)}>
            <ShieldCheck />
            {mode || "Unknown"} mode
          </button>
          <Theme toggle={toggle} />
        </header>
        <div aria-live="polite">
          {(busy || error || notice) && (
            <div className={"notice " + (error ? "warn" : "")}>
              {busy ? (
                <LoaderCircle className="spin" />
              ) : error ? (
                ""
              ) : (
                <CheckCircle2 />
              )}
              {busy || error || notice}
              {!busy && (
                <button
                  onClick={() => {
                    tell("");
                    fail("");
                  }}
                >
                  Dismiss
                </button>
              )}
            </div>
          )}
        </div>
        <main ref={content} className="content">
          <div key={page} className={"view " + (!page ? "chat" : "sheet")}>
            {page > 0 && (
              <>
                <h1>{pages[page]}</h1>
              </>
            )}
            {page === 0 &&
              (!messages.length ? (
                <div className="empty">
                  <img width="62" src="/mark.svg" alt="MissDesk" />
                  <h1>Hi, {student}.</h1>
                  <p>How can I help?</p>
                  <div className="grid">
                    {questions.map((q, i) => {
                      const Icon = [
                        GraduationCap,
                        BookOpen,
                        FileText,
                        CalendarDays,
                      ][i];
                      return (
                        <button key={q} onClick={() => ask(q)}>
                          <Icon />
                          {
                            [
                              "Non-degree courses",
                              "Transfer credits",
                              "Admission requirements",
                              "Book advising",
                            ][i]
                          }
                          <ArrowUpRight />
                        </button>
                      );
                    })}
                  </div>
                  {appointments[0] && (
                    <button onClick={() => go(2)}>
                      <Clock3 />
                      {appointments[0].label} CT
                    </button>
                  )}
                  {conversations.length > 1 &&
                    history(conversations.slice(1, 2))}
                </div>
              ) : (
                <>
                  <div className="row">
                    <a className="btn" href={pdf}>
                      <Download /> Download PDF
                    </a>
                    <button
                      disabled={!!busy}
                      onClick={() =>
                        approve(
                          "Email transcript",
                          "Send the PDF of " +
                            id +
                            " to " +
                            profile?.email +
                            " including advising details.",
                          conv + id + "/email-transcript",
                          { confirmed: true },
                        )
                      }
                    >
                      <Mail /> Email transcript
                    </button>
                  </div>
                  {messages.map((m: Data, i: number) => {
                    const meta = m.metadata || {};
                    return m.role === "user" ? (
                      <p className="bubble" key={i}>
                        {m.content}
                      </p>
                    ) : (
                      <article className="answer" key={i}>
                        <div className="row">
                          <img width="27" src="/mark.svg" alt="" />
                          MissDesk{" "}
                          {meta.evidence_status && (
                            <small
                              className={
                                meta.evidence_status === "source_backed"
                                  ? "tag"
                                  : "warn"
                              }
                            >
                              {meta.evidence_status.replaceAll("_", " ")}
                            </small>
                          )}
                        </div>
                        {(meta.requires_human_review ||
                          (meta.evidence_status &&
                            meta.evidence_status !== "source_backed")) && (
                          <p className="warn">
                            {meta.evidence_status === "human_review_required"
                              ? "Confirm your individual case with Graduate Admissions."
                              : "Some claims may be incomplete. Check with Graduate Admissions."}
                          </p>
                        )}
                        <p>{m.content}</p>
                        {meta.citations?.map((c: Data, j: number) => (
                          <button
                            className="cite"
                            key={j}
                            onClick={() =>
                              show({
                                sources: meta.citations,
                                index: j,
                                retrieval: meta.retrieval_mode,
                              })
                            }
                          >
                            [{j + 1}] {c.document_id} · p. {c.page_start}
                            <span>
                              {c.title} · {c.excerpt}
                            </span>
                          </button>
                        ))}
                        {meta.limitations?.length > 0 && (
                          <details>
                            <summary>Evidence notes</summary>
                            <p className="note warn">
                              {meta.limitations.join(" ")}
                            </p>
                          </details>
                        )}
                        <div className="row">
                          <button
                            className="plain"
                            onClick={() =>
                              navigator.clipboard
                                .writeText(m.content)
                                .then(() => tell("Copied"))
                                .catch(() => fail("Clipboard unavailable"))
                            }
                          >
                            <Copy /> Copy
                          </button>
                          <button
                            className="plain"
                            onClick={() => ask(questions[3])}
                          >
                            Request human assistance
                          </button>
                        </div>
                      </article>
                    );
                  })}
                  {proposal}
                  <div ref={end} />
                </>
              ))}
            {page === 1 && history(conversations)}
            {page === 2 && (
              <>
                <p>
                  {status.google?.calendar_label} · {status.timezone} · 30
                  minutes
                </p>
                {appointments.length === 0 && <p>No upcoming appointments.</p>}
                {appointments.map((a: Data) => (
                  <article key={a.id} className="panel">
                    <label>Confirmed · Admissions advising</label>
                    <h2>{a.label} CT</h2>
                    <p>Email · {a.email_status}</p>
                    <div className="row">
                      <a className="btn" href={a.ics_url}>
                        Download .ics
                      </a>
                      {mode === "test" && a.meet_link ? (
                        <small>Simulated Google Meet</small>
                      ) : (
                        a.meet_link?.startsWith("https://meet.google.com/") && (
                          <a className="btn" href={a.meet_link}>
                            Google Meet
                          </a>
                        )
                      )}
                      <button onClick={() => reschedule(a)}>Reschedule</button>
                      <button
                        className="danger"
                        onClick={() =>
                          approve(
                            "Cancel appointment",
                            "Release " +
                              a.label +
                              " CT. This time may be booked by another student.",
                            "/api/appointments/" + a.id + "/cancel",
                          )
                        }
                      >
                        Cancel appointment
                      </button>
                      {a.email_status === "failed" && (
                        <button
                          onClick={() =>
                            approve(
                              "Retry confirmation email",
                              "Resend confirmation for " + a.label,
                              "/api/appointments/" + a.id + "/retry-email",
                            )
                          }
                        >
                          Retry email
                        </button>
                      )}
                    </div>
                  </article>
                ))}
                <h2>
                  {move ? "Move " + move.label + " to" : "Available times"}
                </h2>
                {move && (
                  <button onClick={() => reschedule(null)}>
                    Stop rescheduling
                  </button>
                )}
                <div className="row">
                  <button
                    className={!day ? "selected" : ""}
                    onClick={() => chooseDay("")}
                  >
                    All days
                  </button>
                  {[
                    ...new Set<string>(
                      slots.map((s: Data) => s.slot.slice(0, 10)),
                    ),
                  ].map((d) => (
                    <button
                      key={d}
                      className={day === d ? "selected" : ""}
                      onClick={() => chooseDay(d)}
                    >
                      {new Date(d + "T12:00").toLocaleDateString("en-US", {
                        weekday: "short",
                        month: "short",
                        day: "numeric",
                      })}
                    </button>
                  ))}
                </div>
                <div className="grid">
                  {slots
                    .filter((s: Data) => s.slot.startsWith(day))
                    .map((s: Data) => (
                      <button
                        key={s.slot}
                        onClick={() =>
                          move
                            ? approve(
                                "Confirm reschedule",
                                "Move " +
                                  move.label +
                                  " to " +
                                  s.label +
                                  " CT. The previous slot will be released.",
                                "/api/appointments/" + move.id + "/reschedule",
                                { new_slot: s.slot },
                              )
                            : ask(
                                "Please book an advising appointment on " +
                                  s.slot.replace("T", " at ") +
                                  " Central time.",
                              )
                        }
                      >
                        <CalendarDays />
                        {s.label} CT
                      </button>
                    ))}
                </div>
                <p>
                  {move
                    ? "Select a replacement time to review."
                    : "Select a time to request a proposal in chat."}
                </p>
                {proposal}
                <h2>{status.google?.gmail_label}</h2>
                {!emails.length && <p>No appointment emails available.</p>}
                {emails.map((e: Data, i: number) => (
                  <details key={i}>
                    <summary>
                      {e.subject} ·{" "}
                      {e.injection_detected ? "Injection flagged" : "Sanitized"}
                    </summary>
                    <p>{e.sender}</p>
                    <p>{e.sanitized_body}</p>
                    <button
                      onClick={() =>
                        ask(
                          "Please check my appointment email and suggest matching times.",
                        )
                      }
                    >
                      Schedule from email
                    </button>
                  </details>
                ))}
              </>
            )}
            {page === 3 && <Trace runs={telemetry.runs || []} />}
            {page === 4 && (
              <Knowledge kb={kb} assist={() => ask(questions[3])} />
            )}
            {page === 5 && <Lab report={report} />}
            {(page === 6 || page === 7) && (
              <Governance
                status={status}
                data={telemetry}
                audit={page === 7}
                proposal={proposal}
                refresh={() => task("Refreshing", refresh)}
              />
            )}
            {page === 8 && (
              <>
                <article className="panel">
                  <label>Demo profile · Switchable, no sign-in</label>
                  <h2>{profile?.full_name}</h2>
                  <select
                    aria-label="Demo student"
                    value={student}
                    disabled={!!busy}
                    onChange={(e) => select(e.target.value)}
                  >
                    {["Chandu", "Maya", "Alex"].map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                  <p>
                    {profile?.program} · {profile?.email} · {profile?.timezone}
                  </p>
                  <p>
                    Preferred period · {profile?.preferences.preferred_period} /
                    Exclusions ·{" "}
                    {profile?.preferences.excluded_days?.join(", ") || "None"}
                  </p>
                  <p>
                    Current scheduling preferences · {context?.day || "Any day"}{" "}
                    / {context?.period || "Any period"}
                  </p>
                </article>
                <h2>Appearance</h2>
                <div className="row">
                  {["system", "light", "dark"].map((t) => (
                    <button
                      key={t}
                      className={theme === t ? "selected" : ""}
                      onClick={() => change(t)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                <h2>Connections</h2>
                <p>
                  {status.llm_model} ·{" "}
                  {status.llm_healthy ? "Connected" : "Unavailable"}
                </p>
                <p>
                  {status.google?.calendar_label} · {status.google?.gmail_label}
                </p>
                <p>
                  {status.rag?.embedding_model} ·{" "}
                  {status.rag?.vector_healthy
                    ? "Vector index ready"
                    : "Vector index unavailable"}
                </p>
              </>
            )}
          </div>
        </main>
        {!page && (
          <div className="compose">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send();
              }}
            >
              <textarea
                ref={input}
                aria-label="Ask MissDesk"
                disabled={!!busy}
                placeholder="Ask about a policy, program, or appointment…"
                rows={1}
                maxLength={600}
                value={draft}
                onChange={(e) => write(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    send();
                  }
                }}
              />
              <div className="row">
                <button
                  className="icon"
                  type="button"
                  aria-label="New chat"
                  disabled={!!busy}
                  onClick={() => open()}
                >
                  <Plus />
                </button>
                <small>
                  {status.llm_healthy
                    ? "Local model connected"
                    : "Model unavailable"}
                </small>
                <small style={{ marginLeft: "auto" }}>{draft.length}/600</small>
                <button
                  className="primary icon"
                  aria-label="Send"
                  disabled={!!busy || !draft.trim() || !id}
                >
                  <ArrowUp />
                </button>
              </div>
            </form>
            <small>AI can make mistakes. Check official sources.</small>
          </div>
        )}
      </div>
      {mobile && (
        <Dialog close={() => menu(false)} title="Navigation">
          <div className="mobileNav">{sidebar}</div>
        </Dialog>
      )}
      {modal && (
        <Dialog
          title={
            modal.title ||
            (cite
              ? "Supporting evidence"
              : modal.palette
                ? "Command palette"
                : "Keyboard shortcuts")
          }
          drawer={!!cite}
          close={() => show(null)}
        >
          {modal.palette ? (
            <>
              <input
                autoFocus
                aria-label="Search"
                placeholder="Find a page, conversation, or action"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
              {commands.map(
                (c, i) =>
                  filtered(c) && (
                    <button
                      key={c}
                      className="line"
                      disabled={i === 9 && !!busy}
                      onClick={() => {
                        show(null);
                        if (i < 9) go(i);
                        else if (i === 9) open();
                        else if (i === 10) toggle();
                        else if (i === 11) show({ shortcuts: true });
                        else location.href = pdf;
                      }}
                    >
                      {c}
                    </button>
                  ),
              )}
              {history(
                conversations.filter((c: Data) =>
                  filtered(c.title + c.conversation_id),
                ),
              )}
            </>
          ) : modal.shortcuts ? (
            <p>
              ⌘ / Ctrl + K · Commands
              <br />
              Enter · Send
              <br />
              Shift + Enter · New line
              <br />
              Escape · Close dialog
            </p>
          ) : cite ? (
            <>
              <label>
                {cite.academic_unit} · {cite.academic_year}
              </label>
              <h2>{cite.title}</h2>
              <p>
                {cite.section} · pp. {cite.page_start}–{cite.page_end}
              </p>
              <p>
                <mark>{cite.excerpt}</mark>
              </p>
              <p>
                Current catalog · {doc?.retrieval_timestamp} ·{" "}
                {doc?.version_status}
              </p>
              <small>
                {cite.chunk_id} · Retrieval · {modal.retrieval || "Unavailable"}
              </small>
              <Official url={cite.source_url + "#page=" + cite.page_start} />
              <div className="row">
                {modal.sources.map((_: Data, i: number) => (
                  <button key={i} onClick={() => show({ ...modal, index: i })}>
                    {i + 1}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <label>
                {student} · {mode} mode
              </label>
              <p>{modal.detail}</p>
              <p>
                {mode === "test"
                  ? "Simulated integrations. Local records may change."
                  : "Live integrations may update calendars or send email."}
              </p>
              <div className="row">
                <button onClick={() => show(null)}>Go back</button>
                <button
                  disabled={!!busy}
                  className={
                    modal.title.startsWith("Cancel") ? "danger" : "primary"
                  }
                  onClick={modal.confirm}
                >
                  Approve action
                </button>
              </div>
            </>
          )}
        </Dialog>
      )}
    </div>
  );
}
