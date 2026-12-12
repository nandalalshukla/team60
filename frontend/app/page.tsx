"use client";

import { useEffect, useRef, useState, type FormEvent, type RefObject } from "react";
import { Icon } from "./icons";
import {
  emergencyMessage,
  fromApi,
  getPreviewReply,
  getSupportArea,
  normalizeReply,
  safetyChoices,
  supportAreas,
  supportApiUrl,
  supportRequest,
  type ChatReply,
  type Contact,
  type Domain,
  type SupportArea,
} from "./support";

type Message = { id: number } & (
  | { role: "student"; text: string }
  | { role: "assistant"; reply: ChatReply }
);

type Turn = { text: string; domain: Domain | null };

function Composer({ draft, setDraft, onSend, busy, welcome, inputRef }: {
  draft: string;
  setDraft: (value: string) => void;
  onSend: (event: FormEvent<HTMLFormElement>) => void;
  busy: boolean;
  welcome?: boolean;
  inputRef?: RefObject<HTMLInputElement | null>;
}) {
  const prompt = welcome ? "What do you need help with today?" : "Write a message…";

  return (
    <form className={`composer${welcome ? " composer--welcome" : ""}`} onSubmit={onSend}>
      <span className="composer-surface" aria-hidden="true" />
      <input ref={inputRef} aria-label={prompt} placeholder={prompt} value={draft} onChange={(event) => setDraft(event.target.value)} autoComplete="off" />
      <button type="submit" aria-label={welcome ? "Start chat" : "Send message"} disabled={busy || !draft.trim()}>
        <Icon name={welcome ? "search" : "arrow"} />
      </button>
    </form>
  );
}

function TopicButtons({ selected, disabled, onSelect }: {
  selected: Domain | null;
  disabled?: boolean;
  onSelect: (area: SupportArea) => void;
}) {
  return (
    <nav className="topics" aria-label="Support topics">
      {supportAreas.map((area) => (
        <button key={area.id} type="button" className="chip topic" aria-pressed={selected === area.id} disabled={disabled} onClick={() => onSelect(area)}
          ref={selected === area.id ? (el) => el?.scrollIntoView({ block: "nearest", inline: "nearest" }) : undefined}>
          <Icon name={area.icon} />
          {area.label}
        </button>
      ))}
    </nav>
  );
}

function phoneLink(phone: string) {
  return `tel:${phone.replace(/[^\d+]/g, "")}`;
}

function ContactCard({ contact }: { contact: Contact }) {
  const office = [contact.office_location, contact.hours].filter(Boolean).join(" · ");
  const role = [contact.role, contact.department].filter(Boolean).join(" · ");

  return (
    <article className="resource">
      <h3>{contact.name}</h3>
      {role && <p>{role}</p>}
      {office && <p>{office}</p>}
      {contact.what_to_bring && <p><strong>Mention or bring</strong> {contact.what_to_bring}</p>}
      <div className="resource-actions">
        {contact.phone && <a href={phoneLink(contact.phone)}>Call <span>{contact.phone}</span></a>}
        {contact.email && <a href={`mailto:${contact.email}`}>Email <span>{contact.email}</span></a>}
      </div>
    </article>
  );
}

function ReplyResources({ reply }: { reply: ChatReply }) {
  return (
    <>
      {reply.contacts?.map((contact, index) => <ContactCard key={`${contact.name}-${index}`} contact={contact} />)}
      {reply.schemes?.map((scheme, index) => (
        <article className="resource" key={`${scheme.name}-${index}`}>
          <h3>{scheme.name}</h3>
          {scheme.benefit && <p>{scheme.benefit}</p>}
          {scheme.eligibility && <p><strong>{scheme.eligibility}</strong>{scheme.reason && ` · ${scheme.reason}`}</p>}
          {scheme.deadline && <p>Apply by {scheme.deadline}</p>}
        </article>
      ))}
      {reply.places?.map((place, index) => (
        <article className="resource" key={`${place.name}-${index}`}>
          <h3>{place.name}</h3>
          <p>{[place.distance, place.rent, place.specialty].filter(Boolean).join(" · ")}</p>
          <div className="resource-actions">
            {place.phone && <a href={phoneLink(place.phone)}>Call <span>{place.phone}</span></a>}
            {place.maps_url && /^https?:\/\//i.test(place.maps_url) && <a href={place.maps_url} target="_blank" rel="noreferrer">Open in Maps</a>}
          </div>
        </article>
      ))}
    </>
  );
}

// One chat per topic tab. "general" holds a chat started from the main search bar
// until the backend tells us which topic it belongs to.
type ThreadKey = Domain | "general";
type Thread = { messages: Message[]; sessionId: string | null; failedTurn: Turn | null };
const emptyThread = (): Thread => ({ messages: [], sessionId: null, failedTurn: null });

function isDomain(value: unknown): value is Domain {
  return supportAreas.some((item) => item.id === value);
}

export default function Home() {
  const [light, setLight] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [current, setCurrent] = useState<ThreadKey>("general");
  const [threads, setThreads] = useState<Partial<Record<ThreadKey, Thread>>>({});
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [activeCrisis, setActiveCrisis] = useState<ChatReply | null>(null);
  const [resetError, setResetError] = useState(false);

  const dialogRef = useRef<HTMLDialogElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const threadsRef = useRef(threads); // latest threads for async code
  const messageId = useRef(0);
  const requestInProgress = useRef(false);

  const thread = threads[current] ?? emptyThread();
  const { messages, failedTurn } = thread;
  const selected = current === "general" ? null : current;
  const lastMessage = messages.at(-1);
  const lastReply = lastMessage?.role === "assistant" ? lastMessage.reply : undefined;
  const area = getSupportArea(selected);
  const quickReplies = (activeCrisis ?? lastReply)?.quick_replies ?? [];

  useEffect(() => {
    if (chatOpen) {
      window.scrollTo(0, 0);
      chatInputRef.current?.focus({ preventScroll: true });
    }
  }, [chatOpen]);

  useEffect(() => {
    const log = logRef.current;
    log?.scrollTo({ top: log.scrollHeight });
  }, [messages, busy, failedTurn, current]);

  function updateThreads(change: (all: Partial<Record<ThreadKey, Thread>>) => Partial<Record<ThreadKey, Thread>>) {
    threadsRef.current = change(threadsRef.current);
    setThreads(threadsRef.current);
  }

  function updateThread(key: ThreadKey, change: (thread: Thread) => Thread) {
    updateThreads((all) => ({ ...all, [key]: change(all[key] ?? emptyThread()) }));
  }

  function nextId() {
    return messageId.current++;
  }

  function openArea(nextArea: SupportArea, carry?: string) {
    if (requestInProgress.current || activeCrisis) return;

    setCurrent(nextArea.id);
    setChatOpen(true);
    setResetError(false);
    // First visit to a tab: greet with the topic's own question and starter chips.
    if (!threadsRef.current[nextArea.id]?.messages.length) {
      const intro: Message = { id: nextId(), role: "assistant", reply: { text: nextArea.prompt, reply_type: "followup", domain: nextArea.id, quick_replies: nextArea.options } };
      updateThread(nextArea.id, (t) => ({ ...t, messages: [intro] }));
    }
    if (carry) void sendMessage({ text: carry, domain: nextArea.id }, nextArea.id);
    else chatInputRef.current?.focus({ preventScroll: true });
  }

  async function sendMessage(turn: Turn, key: ThreadKey = current, retry = false) {
    if (!turn.text || requestInProgress.current) return;

    requestInProgress.current = true;
    setBusy(true);
    setChatOpen(true);
    setResetError(false);
    updateThread(key, (t) => ({
      ...t,
      failedTurn: null,
      messages: retry ? t.messages : [...t.messages, { id: nextId(), role: "student", text: turn.text }],
    }));

    try {
      const before = threadsRef.current[key] ?? emptyThread();
      const previous = activeCrisis ?? before.messages.findLast((m) => m.role === "assistant")?.reply;
      let reply: ChatReply;

      if (supportApiUrl) {
        let sessionId = before.sessionId;
        if (!sessionId) {
          const session = await supportRequest("/api/session", { method: "POST" });
          const data = await session.json();
          if (typeof data.session_id !== "string" || !data.session_id) throw new Error("Missing session ID");
          sessionId = data.session_id as string;
          updateThread(key, (t) => ({ ...t, sessionId }));
        }

        const response = await supportRequest("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: sessionId, message: turn.text, selected_domain: turn.domain }),
        });
        reply = fromApi(await response.json());
        if (typeof reply.text !== "string") throw new Error("Missing reply text");
      } else {
        reply = getPreviewReply(turn.text, turn.domain, previous);
        if (reply.reply_type !== "crisis") await new Promise((resolve) => setTimeout(resolve, 360));
      }

      if (reply.reply_type === "crisis") {
        setActiveCrisis({ ...reply, quick_replies: reply.quick_replies?.length ? reply.quick_replies : safetyChoices });
      } else if (activeCrisis) {
        setActiveCrisis(null); // any non-crisis reply ends the crisis path ("I'm safe")
      }
      updateThread(key, (t) => ({ ...t, messages: [...t.messages, { id: nextId(), role: "assistant", reply }] }));

      // A chat started from the main search bar moves to the topic the backend found.
      if (key === "general" && isDomain(reply.domain) && reply.reply_type !== "crisis") {
        const target = reply.domain;
        updateThreads((all) => ({ ...all, [target]: all.general, general: emptyThread() }));
        setCurrent(target);
      }
    } catch {
      updateThread(key, (t) => ({ ...t, failedTurn: turn }));
    } finally {
      requestInProgress.current = false;
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || requestInProgress.current) return;

    setDraft("");
    void sendMessage({ text, domain: selected });
  }

  async function deleteSession(sessionId: string | null) {
    if (sessionId) await supportRequest(`/api/session/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
  }

  // Header button: forget every chat and go back to the welcome screen.
  async function startOver() {
    if (requestInProgress.current) return;

    requestInProgress.current = true;
    setBusy(true);
    setResetError(false);

    try {
      if (supportApiUrl) await Promise.all(Object.values(threadsRef.current).map((t) => deleteSession(t?.sessionId ?? null)));
      updateThreads(() => ({}));
      setCurrent("general");
      setChatOpen(false);
      setDraft("");
      setActiveCrisis(null);
    } catch {
      setResetError(true);
    } finally {
      setBusy(false);
      requestInProgress.current = false;
    }
  }

  // "Start over" chip: restart only the chat of the current tab.
  async function restartThread() {
    if (requestInProgress.current) return;
    const key = current;
    try {
      if (supportApiUrl) await deleteSession(threadsRef.current[key]?.sessionId ?? null);
    } catch {
      setResetError(true);
      return;
    }
    updateThread(key, () => emptyThread());
    setActiveCrisis(null);
    const tabArea = getSupportArea(key === "general" ? null : key);
    if (tabArea) openArea(tabArea);
    else setChatOpen(false);
  }

  function handleQuickReply(text: string) {
    const value = (activeCrisis ?? lastReply)?.actions?.[text];
    const lastQuestion = messages.findLast((m) => m.role === "student");

    if (value?.startsWith("switch:")) {
      // "Ask in Accommodation": open that tab and ask the same question there.
      const target = getSupportArea(value.slice("switch:".length) as Domain);
      if (target) return openArea(target, lastQuestion?.role === "student" ? lastQuestion.text : undefined);
    }
    if (isDomain(value)) {
      const target = getSupportArea(value);
      if (target) return openArea(target);
    }
    if (normalizeReply(text) === "start over") void restartThread();
    else void sendMessage({ text, domain: selected });
  }

  return (
    <div className={`site${chatOpen ? " site--chat" : ""}`} data-theme={light ? "light" : "dark"}>
      <header className="site-header">
        {chatOpen && <div className="chat-brand"><span className="avatar"><Icon name="chat" /></span> Uni Pal</div>}
        <div className="site-actions">
          {chatOpen && <button className="icon-button" type="button" aria-label="Start over" title="Start over" disabled={busy} onClick={startOver}><Icon name="reset" /></button>}
          <button className="icon-button" type="button" aria-label={light ? "Switch to dark mode" : "Switch to light mode"} title={light ? "Dark mode" : "Light mode"} onClick={() => setLight(!light)}>
            <Icon name={light ? "sun" : "moon"} />
          </button>
          <button className="icon-button" type="button" aria-label="About Uni Pal and urgent help" title="Help" onClick={() => dialogRef.current?.showModal()}>
            <Icon name="help" />
          </button>
        </div>
      </header>

      {chatOpen ? (
        <main className="chat" aria-label="Student support chat">
          <div className="chat-heading">
            <span className="avatar avatar--large"><Icon name={area?.icon ?? "chat"} /></span>
            <div><h1>{area?.label ?? "Student support"}</h1><p>{supportApiUrl ? "Automated student support" : "Preview chat · Automated responses"}</p></div>
          </div>
          <TopicButtons selected={selected} onSelect={(next) => openArea(next)} disabled={busy || Boolean(activeCrisis)} />
          {activeCrisis && (
            <aside className="crisis" role="alert">
              <Icon name="alert" />
              <div>
                <strong>Get urgent help</strong>
                <p>{emergencyMessage}</p>
                <div className="crisis-lines">
                  {activeCrisis.crisis?.helplines?.map((line, index) => (
                    <a key={`${line.name}-${index}`} href={phoneLink(line.number)}>
                      <span>{line.name}</span>
                      <strong>{line.number}</strong>
                      {line.available_hours && <small>{line.available_hours}</small>}
                    </a>
                  ))}
                </div>
              </div>
            </aside>
          )}
          <div className="chat-log" ref={logRef} role="log" aria-label="Conversation" tabIndex={0}>
            {messages.map((message) => message.role === "student" ? (
              <div className="message message--student" key={message.id}>
                <span className="message-author">You</span><p className="bubble">{message.text}</p>
              </div>
            ) : (
              <div className="message message--assistant" key={message.id}>
                <span className="avatar"><Icon name={getSupportArea(message.reply.domain)?.icon ?? "chat"} /></span>
                <div className="message-content">
                  <span className="message-author">{getSupportArea(message.reply.domain)?.label ?? "Uni Pal"}</span>
                  <p className="bubble">{message.reply.text}</p>
                  <ReplyResources reply={message.reply} />
                </div>
              </div>
            ))}
            {!busy && quickReplies.length > 0 && (
              <div className="quick-replies" aria-label="Suggested replies">
                {quickReplies.map((text, index) => <button className="chip" type="button" key={`${text}-${index}`} onClick={() => handleQuickReply(text)}>{text}</button>)}
              </div>
            )}
            {busy && <p className="chat-status" role="status"><span className="typing-dots" aria-hidden="true"><i /><i /><i /></span> One moment…</p>}
            {failedTurn && !busy && <div className="chat-status" role="alert">Your message couldn’t be completed. <button className="chip" type="button" onClick={() => sendMessage(failedTurn, current, true)}>Try again</button></div>}
            {resetError && <p className="chat-status" role="alert">This session couldn’t be cleared. Try Start over again.</p>}
          </div>
          <div className="chat-composer">
            <Composer draft={draft} setDraft={setDraft} onSend={handleSubmit} busy={busy} inputRef={chatInputRef} />
            <p>No sign-in required. <button type="button" onClick={() => dialogRef.current?.showModal()}>Need urgent help?</button></p>
          </div>
        </main>
      ) : (
        <main className="welcome">
          <h1>Uni Pal</h1>
          <p className="welcome-subtitle">Instant self-support for students.</p>
          <Composer draft={draft} setDraft={setDraft} onSend={handleSubmit} busy={busy} welcome />
          <TopicButtons selected={selected} onSelect={(next) => openArea(next)} />
        </main>
      )}

      <dialog ref={dialogRef} className="help-dialog" aria-labelledby="help-title">
        <div className="help-heading">
          <span className="avatar avatar--large"><Icon name="help" /></span>
          <form method="dialog"><button className="icon-button" type="submit" aria-label="Close help"><Icon name="close" /></button></form>
        </div>
        <h2 id="help-title">About Uni Pal</h2>
        <p>Uni Pal helps you find the right kind of student support. Choose a topic or start by telling us what’s on your mind.</p>
        <p>{supportApiUrl ? "You’re chatting with automated support. For professional advice, reach out to your university’s support team." : "This preview uses scripted replies. Your messages stay in this tab and are cleared when you reload or start over."}</p>
        <section className="help-urgent">
          <h3>Need urgent help?</h3>
          <p>{emergencyMessage}</p>
          <a href="https://www.who.int/news-room/questions-and-answers/item/suicide" target="_blank" rel="noreferrer">Emergency guidance from WHO</a>
        </section>
      </dialog>
    </div>
  );
}
