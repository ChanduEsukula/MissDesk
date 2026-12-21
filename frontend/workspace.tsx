import { useState, useEffect, useRef } from "react";
import type { ReactNode } from "react";

function renderInlineMarkdown(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  // Require balanced non-whitespace boundaries for *italic* so stray bullets or unmatched asterisks
  // like "Day and evening:* $225.00" never render broken literal asterisks.
  const tokenRe =
    /(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*([^*]+?)\*\*|(?<!\*)\*(?!\s)([^*]+?)(?<!\s)\*(?!\*)|`([^`]+)`|(https?:\/\/[^\s<>()]+))/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let k = 0;
  const cleanPlain = (s: string) => s.replace(/(^|\s)\*(?=\s|$)|(?<=[:.,;])\*(?=\s|$)/g, "$1");
  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(cleanPlain(text.slice(lastIndex, match.index)));
    }
    if (match[2] && match[3]) {
      nodes.push(
        <a key={k++} href={match[3]} target="_blank" rel="noopener noreferrer">
          {match[2]}
        </a>,
      );
    } else if (match[4]) {
      nodes.push(<strong key={k++}>{match[4]}</strong>);
    } else if (match[5]) {
      nodes.push(<em key={k++}>{match[5]}</em>);
    } else if (match[6]) {
      nodes.push(<code key={k++}>{match[6]}</code>);
    } else if (match[7]) {
      const cleanUrl = match[7].replace(/[.,;!?]+$/, "");
      const trailing = match[7].slice(cleanUrl.length);
      nodes.push(
        <a key={k++} href={cleanUrl} target="_blank" rel="noopener noreferrer">
          {cleanUrl}
        </a>,
      );
      if (trailing) nodes.push(trailing);
    }
    lastIndex = tokenRe.lastIndex;
  }
  if (lastIndex < text.length) {
    nodes.push(cleanPlain(text.slice(lastIndex)));
  }
  return nodes;
}

function CardActions({ trace, children }: { trace?: Data; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  if (!trace?.turn_plan) return <div className="card-actions">{children}</div>;
  const tp = trace.turn_plan || {};
  const tools: string[] = trace.tools_executed || [];
  const corr = trace.corrective_rounds || {};
  const gov = trace.governance || {};
  const comp = trace.compute || {};
  return (
    <>
      <div className="card-actions">
        {children}
        <button
          type="button"
          className="plain"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <Workflow /> {open ? "Hide reasoning" : "Inspect reasoning"}
        </button>
      </div>
      <div className="reasoning-wrap" aria-hidden={!open} inert={!open}>
        <div>
          <div className="reasoning-card">
            <div className="reasoning-row">
              <strong>Planner ({tp.planner_mode || "fallback"})</strong>
              <span>
                Intent: <code>{tp.intent}</code> · Continuity:{" "}
                <code>{tp.topic_continuity}</code>
                {tp.active_program ? ` · Program: ${tp.active_program}` : ""}
                {tp.department ? ` · Office: ${tp.department}` : ""}
              </span>
            </div>
            {tp.standalone_query && tp.standalone_query !== tp.raw_query && (
              <div className="reasoning-row">
                <strong>Resolved query</strong>
                <span>{tp.standalone_query}</span>
              </div>
            )}
            <div className="reasoning-row">
              <strong>Tools executed</strong>
              <span>
                {tools.length > 0 ? (
                  tools.map((t, i) => (
                    <code key={i} style={{ marginRight: "0.3rem" }}>
                      {t}
                    </code>
                  ))
                ) : (
                  <em>Direct response (no external tool call)</em>
                )}
              </span>
            </div>
            {corr.ran && (
              <div className="reasoning-row">
                <strong>Corrective Round 2</strong>
                <span>
                  Actions: {(corr.actions || []).join(", ") || "mcp_fallback"}
                  {corr.queries?.length ? ` · Query: "${corr.queries[0]}"` : ""}
                  {corr.extra_urls?.length ? ` · Extra URLs: ${corr.extra_urls.length}` : ""}
                </span>
              </div>
            )}
            <div className="reasoning-row">
              <strong>Compute &amp; Latency</strong>
              <span className="num">
                Model: <code>{comp.model_name || "gemini-helium"}</code> · Tokens:{" "}
                <code>
                  {comp.prompt_tokens || 0} in / {comp.completion_tokens || 0} out ({comp.total_tokens || 0} total)
                </code>{" "}
                · Latency: <code>{Math.round(comp.latency_ms || 0)} ms</code> · Est. cost:{" "}
                <code>${Number(comp.estimated_cost_usd || 0).toFixed(5)}</code>
              </span>
            </div>
            <div className="reasoning-row">
              <strong>Governance</strong>
              <span>
                Evidence: <code>{gov.evidence_status || "direct"}</code> · Guardrails:{" "}
                {(gov.guardrails_checked || []).map((g: string, i: number) => (
                  <code key={i} style={{ marginRight: "0.3rem" }}>
                    {g}
                  </code>
                ))}
              </span>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

// Add visual breaks to long, unstructured replies without changing copied text.
function readingParagraphs(line: string) {
  if (/[*`\[\]]/.test(line) || !Intl.Segmenter) return [line];
  const paragraphs: string[] = [];
  let current = "";
  for (const { segment } of new Intl.Segmenter("en", { granularity: "sentence" }).segment(line)) {
    if (current.length >= 120 && !/(?:\bSt|\bDr|\bMr|\bMs|\bMrs|\b[A-Z]|[ap]\.m)\.\s*$/i.test(current)) {
      paragraphs.push(current);
      current = "";
    }
    current += segment;
  }
  return [...paragraphs, current];
}

function RichMessage({ text }: { text: string }) {
  // Models sometimes omit blank lines around a list.
  const blocks: { isList: boolean; lines: string[] }[] = [];
  let current: (typeof blocks)[number] | undefined;
  for (const line of (text || "").split("\n").map((l) => l.trim())) {
    if (!line) {
      current = undefined;
      continue;
    }
    const isList = /^[-*•]\s+/.test(line);
    if (!isList && line.length >= 340) {
      for (const paragraph of readingParagraphs(line)) {
        blocks.push({ isList: false, lines: [paragraph] });
      }
      current = undefined;
      continue;
    }
    if (current?.isList !== isList) {
      current = { isList, lines: [] };
      blocks.push(current);
    }
    current.lines.push(line);
  }
  return (
    <div className="rich-msg">
      {blocks.map(({ lines, isList }, idx) => {
        if (isList) {
          return (
            <ul key={idx}>
              {lines.map((l, j) => (
                <li key={j}>{renderInlineMarkdown(l.replace(/^[-*•]\s+/, ""))}</li>
              ))}
            </ul>
          );
        }
        return (
          <p key={idx}>
            {lines.map((l, j) => (
              <span key={j}>
                {j > 0 && <br />}
                {renderInlineMarkdown(l)}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}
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
  UserPlus,
} from "lucide-react";

const DEFAULT_STUDENTS: Data[] = [
  { name: "Chandu", full_name: "Chandu Esukula", program: "M.S. in Artificial Intelligence" },
  { name: "Maya", full_name: "Maya Patel", program: "M.S. in Data Science" },
  { name: "Alex", full_name: "Alex Rivera", program: "M.S. in Software Engineering" },
  { name: "Priya", full_name: "Priya Nair", program: "M.S. in Mechanical Engineering" },
  { name: "Jordan", full_name: "Jordan Brooks", program: "Undergraduate (Prospective)" },
  { name: "Luis", full_name: "Luis Morales", program: "M.S. in Software Management" },
  { name: "Sam", full_name: "Samira Al-Mansoor", program: "M.S. in Mechanical Engineering" },
  { name: "Noor", full_name: "Noor Hassan", program: "M.A. in Music Education" },
  { name: "Emma", full_name: "Emma Lindqvist", program: "MBA (Opus College of Business)" },
  { name: "Kai", full_name: "Kai Chen", program: "M.S. in Electrical Engineering" },
];

async function sha256ConsentHash(
  fullName: string,
  email: string,
  phone: string,
  program: string,
  topic: string,
): Promise<string> {
  const payload = [
    (fullName || "").trim(),
    (email || "").trim().toLowerCase(),
    (phone || "").trim(),
    (program || "").trim(),
    (topic || "").trim(),
  ].join("|");
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(payload));
  const hex = Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  return hex.slice(0, 24);
}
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
  "I graduated in transportation design. Can I study mechanical engineering?",
  "What is the library closing time today?",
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
    [move, reschedule] = useState<Data | null>(null),
    [departments, setDepartments] = useState<Data[]>([]),
    [students, setStudents] = useState<Data[]>(DEFAULT_STUDENTS),
    [inquiries, setInquiries] = useState<Data>({ email_drafts: [], escalation_cases: [], salesforce_leads: [] }),
    [composer, setComposer] = useState<Data | null>(null),
    [sendingEmail, setSendingEmail] = useState(false),
    [handoff, setHandoff] = useState<Data | null>(null),
    [sfLead, setSfLead] = useState<Data | null>(null),
    [sfConsent, setSfConsent] = useState(false),
    [submittingLead, setSubmittingLead] = useState(false);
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
  const compute = telemetry.compute_summary || {};
  const tokens = compute.total_tokens || 0;
  const latency = telemetry.runs?.[0]?.latency_ms;
  const model = status.llm_provider === "gemini"
    ? (status.llm_model || "gemini-helium").replaceAll("-", " ").replace(/\b\w/g, (c: string) => c.toUpperCase())
    : "Llama 3.2 3B";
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
    api("/api/inquiries" + params).then(setInquiries).catch(() => {});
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
    api("/api/departments").then((d) => setDepartments(d.departments || [])).catch(() => {});
    api("/api/students").then((d) => {
      if (d.students?.length) setStudents(d.students);
    }).catch(() => {});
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
    task("Checking the university catalog", async () => {
      write("");
      patch({ messages: [...messages, { role: "user", content: message }] });
      try {
        const d = await api("/chat", { student, message, conversation_id: id });
        offer((d.offers || []).map((o: Data) => ({ ...o, cid: id })));
        if (d.email_draft) {
          setComposer({
            ...d.email_draft,
            _savedNotice:
              d.knowledge_route === "draft_revision"
                ? "Draft updated in place from chat — review before sending."
                : "Draft ready for review — nothing has been sent.",
          });
        }
        if (d.escalation_case) setHandoff(d.escalation_case);
        await load(d.conversation_id);
      } catch (e) {
        patch({ messages });
        write(message);
        throw e;
      }
      await refresh();
    });
  }
  async function openEmailComposer(department_id?: string, existing?: Data) {
    if (existing) {
      setComposer(existing);
      return;
    }
    if (!id) return;
    task("Preparing your email", async () => {
      const d = await api("/api/email/draft", {
        student,
        conversation_id: id,
        department_id: department_id || null,
      });
      setComposer(d);
      await refresh();
    });
  }
  async function updateComposerField(patchBody: Data) {
    if (!composer?.draft_id) return;
    try {
      // Preserve any unsaved local subject/body edits before department or tone changes
      const payload: Data = { student, ...patchBody };
      if (patchBody.department_id && payload.subject === undefined) {
        payload.subject = composer.subject;
        payload.body = composer.body;
      }
      if (patchBody.tone) {
        // Save current text first so server rewrites from the user's latest edits
        await fetch("/api/email/draft/" + composer.draft_id, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ student, subject: composer.subject, body: composer.body }),
        });
      }
      const d = await fetch("/api/email/draft/" + composer.draft_id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = await d.json();
      if (!d.ok) throw new Error(json.detail || "Could not update draft");
      const notice = patchBody.tone
        ? `Draft updated (${patchBody.tone === "standard" ? "regenerated" : patchBody.tone.replaceAll("_", " ")})`
        : "Draft saved";
      setComposer((prev: Data | null) => ({ ...(prev || {}), ...json, _savedNotice: notice }));
      tell(notice);
      await refresh();
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function sendComposerEmail() {
    if (!composer?.draft_id || sendingEmail) return;
    setSendingEmail(true);
    fail("");
    try {
      // Persist any pending local edits before sending so draft_version_hash matches visible content
      const saved = await fetch("/api/email/draft/" + composer.draft_id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student,
          subject: composer.subject,
          body: composer.body,
          department_id: composer.department?.department_id || composer.department_id,
        }),
      });
      const savedJson = await saved.json();
      if (!saved.ok) throw new Error(savedJson.detail || "Could not validate draft");
      const res = await api("/api/email/send", {
        student,
        draft_id: savedJson.draft_id,
        draft_version_hash: savedJson.draft_version_hash,
        idempotency_key: "ui-" + savedJson.draft_id + "-" + savedJson.draft_version_hash,
      });
      setComposer((prev: Data | null) => ({ ...(prev || {}), ...savedJson, ...res }));
      tell(res.message || "Email processed.");
      await refresh();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setSendingEmail(false);
    }
  }
  async function openHandoffSummary(department_id?: string, reason?: string) {
    if (!id) return;
    task("Preparing handoff summary", async () => {
      const c = await api("/api/escalations", {
        student,
        conversation_id: id,
        department_id: department_id || null,
        reason: reason || "Student requested human assistance",
      });
      setHandoff(c);
      await refresh();
    });
  }
  async function openSalesforceModal(department_id?: string, program?: string) {
    if (!id) return;
    setSfConsent(false);
    task("Preparing counselor inquiry", async () => {
      const preview = await api("/api/salesforce/preview", {
        student,
        conversation_id: id,
        department_id: department_id || null,
        intended_program: program || null,
      });
      setSfLead(preview);
    });
  }
  async function submitSalesforceLead() {
    if (!sfLead || !sfConsent || submittingLead || !id) return;
    setSubmittingLead(true);
    fail("");
    try {
      const consent_hash = await sha256ConsentHash(
        sfLead.full_name,
        sfLead.email,
        sfLead.phone || "",
        sfLead.intended_program,
        sfLead.inquiry_topic,
      );
      const res = await api("/api/salesforce/lead", {
        student,
        conversation_id: id,
        full_name: sfLead.full_name,
        email: sfLead.email,
        phone: sfLead.phone || "",
        intended_program: sfLead.intended_program,
        inquiry_topic: sfLead.inquiry_topic,
        department_name: sfLead.department_name || "University of St. Thomas Admissions",
        consent_granted: true,
        consent_hash,
      });
      setSfLead({ ...sfLead, ...res, _created: true });
      tell(res.message || `Counselor inquiry created (${res.lead_id}).`);
      await refresh();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      setSubmittingLead(false);
    }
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
            <div className={"notice " + (busy ? "thinking" : error ? "warn" : "")}>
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
        {page === 0 && (
          <div className="telemetry-bar" aria-label="Live compute and governance telemetry">
            <span className="tel-pill" title={status.llm_model}>
              <span className="tel-dot" />
              <strong>{model}</strong>
            </span>
            <span className="tel-pill" title={`${tokens.toLocaleString()} total tokens`}>
              {tokens >= 1000 ? (tokens / 1000).toFixed(1) + "k" : tokens} tok
            </span>
            <span className="tel-pill" title="Estimated total cost">
              ${Number(compute.estimated_total_cost_usd || 0).toFixed(3)}
            </span>
            <span className="tel-pill" title="Latest response time">
              {latency == null ? "—" : (latency / 1000).toFixed(1) + "s"}
            </span>
            <button
              type="button"
              className="tel-pill tel-gov"
              onClick={() => go(6)}
              title="Open AI Governance dashboard"
            >
              <ShieldCheck />
              <span>Guardrails Active</span>
            </button>
          </div>
        )}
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
                              "Engineering prerequisites",
                              "Library hours & events",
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
                  <div className="row transcript">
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
                          {meta.evidence_status && meta.evidence_status !== "out_of_scope" && (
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
                          {meta.evidence_status !== "out_of_scope" &&
                            (meta.knowledge_route === "time_sensitive_live" ||
                              meta.mcp_verified_urls?.length > 0) && (
                            <small className="tag">Live website MCP</small>
                          )}
                          {meta.reasoning_trace?.compute && (
                            <small className="micro-tel num">
                              {meta.reasoning_trace.compute.total_tokens || 0} tok ·{" "}
                              {((meta.reasoning_trace.compute.latency_ms || 0) / 1000).toFixed(1)}s · $
                              {Number(meta.reasoning_trace.compute.estimated_cost_usd || 0).toFixed(4)} ·{" "}
                              {meta.reasoning_trace.compute.provider === "gemini" ? "Gemini" : "Local"}
                            </small>
                          )}
                        </div>
                        {meta.evidence_status !== "out_of_scope" &&
                          (meta.requires_human_review ||
                            (meta.evidence_status &&
                              meta.evidence_status !== "source_backed")) && (
                          <p className="soft-warn">
                            {meta.evidence_status === "human_review_required"
                              ? "Individual review recommended with the appropriate University of St. Thomas office."
                              : "Some details may require confirmation with the official department."}
                          </p>
                        )}
                        <RichMessage text={m.content} />
                        {meta.evidence_status !== "out_of_scope" && meta.citations?.length > 0 && (
                          <section className="sources">
                            <h3>Sources</h3>
                            <div className="cite-grid">
                              {meta.citations.map((c: Data, j: number) => {
                                const badge =
                                  c.document_id === "bls-ooh-live"
                                    ? "BLS"
                                    : c.document_id === "ust-live-web-mcp"
                                      ? "Live"
                                      : "PDF";
                                return (
                                  <button
                                    type="button"
                                    className="cite"
                                    key={j}
                                    title={[c.human_label || c.title, c.excerpt].filter(Boolean).join("\n")}
                                    onClick={() =>
                                      show({
                                        sources: meta.citations,
                                        index: j,
                                        retrieval: meta.retrieval_mode,
                                      })
                                    }
                                  >
                                    <div className="cite-head">
                                      <b className="cite-badge">{badge}</b>
                                      <em className="cite-title">
                                        [{j + 1}]{" "}
                                        {(c.human_label ||
                                          `${c.title} · Page ${c.page_start}`).replace(/\s+/g, " ").trim()}
                                      </em>
                                    </div>
                                  </button>
                                );
                              })}
                            </div>
                          </section>
                        )}
                        {meta.followup_chips?.length > 0 && (
                          <div className="followup-chips" aria-label="Suggested next questions">
                            {meta.followup_chips.map((fc: Data, k: number) => (
                              <button
                                key={k}
                                type="button"
                                className="followup-chip"
                                disabled={!!busy}
                                onClick={() => ask(fc.prompt)}
                              >
                                {fc.label} <ArrowUpRight />
                              </button>
                            ))}
                          </div>
                        )}
                        {meta.evidence_status !== "out_of_scope" && meta.recommended_department && (
                          <div className="note dept-bar">
                            <GraduationCap />
                            <span>
                              <strong>
                                {meta.recommended_department.department_name}
                              </strong>
                              {meta.recommended_department.official_email && (
                                <span>{meta.recommended_department.official_email}</span>
                              )}
                              {meta.recommended_department.official_phone && (
                                <span>{meta.recommended_department.official_phone}</span>
                              )}
                            </span>
                          </div>
                        )}
                        {meta.limitations?.length > 0 && (
                          <details>
                            <summary>Evidence notes</summary>
                            <p className="note soft-warn">
                              {meta.limitations.join(" ")}
                            </p>
                          </details>
                        )}
                        <CardActions trace={meta.reasoning_trace}>
                          {meta.evidence_status !== "out_of_scope" && (
                            <>
                              <button
                                className="plain"
                                onClick={() =>
                                  openEmailComposer(
                                    meta.recommended_department?.department_id,
                                    meta.email_draft || undefined,
                                  )
                                }
                              >
                                <Mail /> Draft email
                              </button>
                              <button
                                className="plain"
                                onClick={() => {
                                  const url =
                                    meta.recommended_department?.appointment_url ||
                                    "https://go.oncehub.com/USTGraduateAdmissions";
                                  window.open(url, "_blank", "noopener,noreferrer");
                                  tell(
                                    "Opened official scheduler — continue booking in the new tab (nothing booked here).",
                                  );
                                }}
                              >
                                <CalendarDays /> Schedule appointment
                              </button>
                              <button
                                className="plain"
                                onClick={() =>
                                  openSalesforceModal(
                                    meta.recommended_department?.department_id,
                                    meta.reasoning_trace?.turn_plan?.active_program,
                                  )
                                }
                              >
                                <UserPlus /> Connect with counselor
                              </button>
                              <button
                                className="plain"
                                onClick={() =>
                                  openHandoffSummary(
                                    meta.recommended_department?.department_id,
                                  )
                                }
                              >
                                <FileText /> Prepare handoff summary
                              </button>
                            </>
                          )}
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
                        </CardActions>
                      </article>
                    );
                  })}
                  {proposal}
                  <div ref={end} />
                </>
              ))}
            {page === 1 && (
              <>
                {history(conversations)}
                {(inquiries.email_drafts?.length > 0 ||
                  inquiries.escalation_cases?.length > 0 ||
                  inquiries.salesforce_leads?.length > 0) && (
                  <section className="panel inquiries">
                    <label>Student Inquiry History</label>
                    {inquiries.salesforce_leads?.map((ld: Data) => (
                      <div key={ld.lead_id} className="row">
                        <span>
                          <strong>Salesforce CRM Lead · {ld.lead_id}</strong> · {ld.intended_program}
                          <br />
                          <small>
                            {ld.department_name} · {ld.mode === "salesforce_live" ? "Live Salesforce" : "Sandbox Mode"} · Consented
                          </small>
                        </span>
                        <span className="tag">Created</span>
                      </div>
                    ))}
                    {inquiries.email_drafts?.map((d: Data) => (
                      <div key={d.draft_id} className="row">
                        <span>
                          <strong>{d.department_name}</strong> · {d.subject}
                          <br />
                          <small>
                            To: {d.to_email || "Official contact webpage"} · Status:{" "}
                            {d.status.replaceAll("_", " ")}
                          </small>
                        </span>
                        <button
                          className="plain"
                          onClick={() => openEmailComposer(d.department_id, d)}
                        >
                          Open draft
                        </button>
                      </div>
                    ))}
                    {inquiries.escalation_cases?.map((c: Data) => (
                      <div key={c.case_id} className="row">
                        <span>
                          <strong>Handoff · {c.department_name}</strong> · {c.student_question}
                          <br />
                          <small>Local summary (no external ticket created)</small>
                        </span>
                        <button className="plain" onClick={() => setHandoff(c)}>
                          View summary
                        </button>
                      </div>
                    ))}
                  </section>
                )}
              </>
            )}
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
            {page === 3 && (
              <Trace
                runs={telemetry.runs || []}
                compute={telemetry.compute_summary}
                status={status}
              />
            )}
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
                    {students.map((s: Data) => (
                      <option key={s.name} value={s.name}>
                        {s.name} — {s.program}
                      </option>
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
                <div className="settings-grid">
                  <section className="panel">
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
                  </section>
                  <section className="panel">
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
                  </section>
                </div>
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
                    ? status.llm_provider === "gemini"
                      ? `${status.llm_model || "gemini-helium"} connected (local standby)`
                      : "Local model connected"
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
      {composer && (
        <Dialog
          title="AI Email Concierge"
          close={() => setComposer(null)}
        >
          <div className="composer-form">
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: "0.4rem" }}>
              <small className="tag">
                {composer.mode === "live" ? "Live Gmail Mode" : "Test Mode (Simulated)"} ·{" "}
                {(composer.status || "ready_for_review").replaceAll("_", " ")}
              </small>
              {composer.verified_source_url && (
                <Official url={composer.verified_source_url} />
              )}
            </div>
            {composer._savedNotice && (
              <div className="composer-saved" role="status">
                {composer._savedNotice}
              </div>
            )}
            <div className="composer-field">
              <label htmlFor="composer-dept">Department</label>
              <select
                id="composer-dept"
                className="composer-input"
                value={composer.department?.department_id || composer.department_id || "grad_admissions"}
                disabled={sendingEmail || composer.status === "sent" || composer.status === "simulated_test_mode"}
                onChange={(e) => updateComposerField({ department_id: e.target.value })}
              >
                {departments.map((dept: Data) => (
                  <option key={dept.department_id} value={dept.department_id}>
                    {dept.department_name} {dept.official_email ? `(${dept.official_email})` : "(Phone / Web only)"}
                  </option>
                ))}
              </select>
            </div>
            <div className="composer-field">
              <label htmlFor="composer-to">To (Verified Department Inbox)</label>
              <input
                id="composer-to"
                className="composer-input"
                readOnly
                value={composer.to_email || "No public inbox — copy draft into official contact webpage"}
              />
              <small>From: {composer.from_identity}</small>
            </div>
            <div className="composer-field">
              <label htmlFor="composer-subject">Subject</label>
              <input
                id="composer-subject"
                className="composer-input"
                value={composer.subject || ""}
                disabled={sendingEmail || composer.status === "sent" || composer.status === "simulated_test_mode"}
                onChange={(e) => setComposer({ ...composer, subject: e.target.value, _savedNotice: "" })}
              />
            </div>
            <div className="composer-field">
              <label htmlFor="composer-body">Message (review &amp; edit before sending)</label>
              <textarea
                id="composer-body"
                className="composer-textarea"
                rows={9}
                value={composer.body || ""}
                disabled={sendingEmail || composer.status === "sent" || composer.status === "simulated_test_mode"}
                onChange={(e) => setComposer({ ...composer, body: e.target.value, _savedNotice: "" })}
              />
            </div>
            <div className="composer-toolbar" role="group" aria-label="AI rewrite controls">
              <small className="composer-toolbar-label">AI Rewrite:</small>
              {(["shorter", "more_professional", "more_detailed", "standard"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  className="composer-chip"
                  disabled={sendingEmail || composer.status === "sent" || composer.status === "simulated_test_mode"}
                  onClick={() => updateComposerField({ tone: t })}
                >
                  {t === "standard" ? "Regenerate" : t.replaceAll("_", " ")}
                </button>
              ))}
              <button
                type="button"
                className="composer-chip"
                disabled={sendingEmail || composer.status === "sent" || composer.status === "simulated_test_mode"}
                onClick={() =>
                  updateComposerField({
                    subject: composer.subject,
                    body: composer.body,
                  })
                }
              >
                Save draft
              </button>
              <button
                type="button"
                className="composer-chip"
                onClick={() =>
                  navigator.clipboard
                    .writeText(`To: ${composer.to_email}\nSubject: ${composer.subject}\n\n${composer.body}`)
                    .then(() => tell("Draft copied"))
                    .catch(() => fail("Clipboard unavailable"))
                }
              >
                <Copy /> Copy
              </button>
            </div>
            {composer.message && (
              <p className="note">{composer.message}</p>
            )}
            <div className="row" style={{ justifyContent: "flex-end", gap: "0.5rem" }}>
              <button type="button" onClick={() => setComposer(null)}>
                {composer.status === "sent" || composer.status === "simulated_test_mode" ? "Close" : "Cancel"}
              </button>
              {composer.to_email &&
                composer.status !== "sent" &&
                composer.status !== "simulated_test_mode" && (
                  <button
                    type="button"
                    className="primary"
                    disabled={sendingEmail}
                    onClick={sendComposerEmail}
                  >
                    <Mail /> {sendingEmail ? "Sending..." : "Send email"}
                  </button>
                )}
            </div>
          </div>
        </Dialog>
      )}
      {sfLead && (
        <Dialog
          title="Connect with a Counselor (Salesforce CRM)"
          close={() => setSfLead(null)}
        >
          <div className="composer-form">
            <div className="row" style={{ justifyContent: "space-between", flexWrap: "wrap", gap: "0.4rem" }}>
              <small className="tag">
                {sfLead.mode === "salesforce_live"
                  ? "Live Salesforce REST API"
                  : "Salesforce Sandbox / Test Mode"}
              </small>
              {sfLead.lead_id && <small className="tag">{sfLead.lead_id}</small>}
            </div>
            <div className="sf-consent-box">
              <strong>Responsible &amp; Ethical AI Consent Notice:</strong>{" "}
              {sfLead.consent_notice}
            </div>
            {sfLead._created ? (
              <div className="composer-saved" role="status">
                <strong>Lead Created ({sfLead.lead_id})</strong> — {sfLead.message}
              </div>
            ) : (
              <>
                <div className="composer-field">
                  <label htmlFor="sf-name">Full Name</label>
                  <input
                    id="sf-name"
                    className="composer-input"
                    value={sfLead.full_name || ""}
                    disabled={submittingLead}
                    onChange={(e) => setSfLead({ ...sfLead, full_name: e.target.value })}
                  />
                </div>
                <div className="composer-field">
                  <label htmlFor="sf-email">Email</label>
                  <input
                    id="sf-email"
                    type="email"
                    className="composer-input"
                    value={sfLead.email || ""}
                    disabled={submittingLead}
                    onChange={(e) => setSfLead({ ...sfLead, email: e.target.value })}
                  />
                </div>
                <div className="composer-field">
                  <label htmlFor="sf-phone">Phone (Optional)</label>
                  <input
                    id="sf-phone"
                    className="composer-input"
                    placeholder="(651) 555-0199"
                    value={sfLead.phone || ""}
                    disabled={submittingLead}
                    onChange={(e) => setSfLead({ ...sfLead, phone: e.target.value })}
                  />
                </div>
                <div className="composer-field">
                  <label htmlFor="sf-program">Intended Program</label>
                  <input
                    id="sf-program"
                    className="composer-input"
                    value={sfLead.intended_program || ""}
                    disabled={submittingLead}
                    onChange={(e) => setSfLead({ ...sfLead, intended_program: e.target.value })}
                  />
                </div>
                <div className="composer-field">
                  <label htmlFor="sf-topic">Brief Inquiry Topic (Health/Sensitive turns excluded)</label>
                  <textarea
                    id="sf-topic"
                    className="composer-textarea"
                    rows={3}
                    value={sfLead.inquiry_topic || ""}
                    disabled={submittingLead}
                    onChange={(e) => setSfLead({ ...sfLead, inquiry_topic: e.target.value })}
                  />
                </div>
                <label className="sf-consent-check">
                  <input
                    type="checkbox"
                    checked={sfConsent}
                    disabled={submittingLead}
                    onChange={(e) => setSfConsent(e.target.checked)}
                  />
                  <span>
                    I consent to share these details with UST Admissions for follow-up.
                  </span>
                </label>
              </>
            )}
            <div className="row" style={{ justifyContent: "flex-end", gap: "0.5rem" }}>
              <button type="button" onClick={() => setSfLead(null)}>
                {sfLead._created ? "Close" : "Cancel"}
              </button>
              {!sfLead._created && (
                <button
                  type="button"
                  className="primary"
                  disabled={!sfConsent || submittingLead}
                  onClick={submitSalesforceLead}
                >
                  <UserPlus /> {submittingLead ? "Creating Lead..." : "Confirm & Create Lead"}
                </button>
              )}
            </div>
          </div>
        </Dialog>
      )}
      {handoff && (
        <Dialog
          title="Human Handoff Summary"
          close={() => setHandoff(null)}
        >
          <div className="handoff">
            <label>
              Recommended office · {handoff.department?.department_name || handoff.department_name}
            </label>
            <p className="note">
              {handoff.note || "Saved locally for your review. No university ticket was created and nothing has been transmitted."}
            </p>
            <p>
              <strong>Question:</strong> {handoff.student_question}
            </p>
            <p>
              <strong>Context:</strong> {handoff.conversation_context}
            </p>
            {handoff.department && (
              <p>
                <strong>Contact:</strong>{" "}
                {handoff.department.official_email || "Official contact webpage"} ·{" "}
                {handoff.department.official_phone} · {handoff.department.office_location}
              </p>
            )}
            <div className="row" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
              {handoff.department?.official_email && (
                <button
                  type="button"
                  className="primary"
                  onClick={() => {
                    const deptId = handoff.department.department_id;
                    setHandoff(null);
                    openEmailComposer(deptId);
                  }}
                >
                  <Mail /> Draft email to department
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  const text = `Department: ${handoff.department?.department_name || handoff.department_name}\nQuestion: ${handoff.student_question}\nContext: ${handoff.conversation_context}`;
                  navigator.clipboard
                    .writeText(text)
                    .then(() => tell("Handoff summary copied"))
                    .catch(() => fail("Clipboard unavailable"));
                }}
              >
                <Copy /> Copy summary
              </button>
              {handoff.department?.official_webpage && (
                <Official url={handoff.department.official_webpage} />
              )}
              <button type="button" onClick={() => setHandoff(null)}>
                Continue chatting
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </div>
  );
}
