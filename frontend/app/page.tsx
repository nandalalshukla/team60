"use client";

import Image from "next/image";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { AgentAvatar, AgentPicker } from "./agents";
import { encodeAttachment } from "./attachments";
import { Composer } from "./composer";
import sahayLogo from "./icon.png";
import { Icon } from "./icons";
import {
  emergencyMessage,
  fromApi,
  getPreviewReply,
  getSupportArea,
  normalizeReply,
  safetyChoices,
  SupportApiError,
  supportAreas,
  supportApiUrl,
  supportRequest,
  type ChatReply,
  type Contact,
  type Domain,
  type SupportArea,
} from "./support";

type Message = { id: number } & (
  | { role: "student"; text: string; attachmentNames?: string[] }
  | { role: "assistant"; reply: ChatReply }
);

type Turn = { text: string; domain: Domain | null; attachments?: File[] };
const counsellingPhone = "14416"; // India's Tele-MANAS counselling line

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

function MessageDraft({ text }: { text: string }) {
  const [draft, setDraft] = useState(text);
  const [notice, setNotice] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(draft);
      setNotice("Draft copied.");
    } catch {
      setNotice("Select the text to copy it manually.");
    }
  }

  return (
    <div className="resource message-draft">
      <textarea aria-label="Edit the draft message" rows={5} value={draft} onChange={(event) => {
        setDraft(event.target.value);
        setNotice("");
      }} />
      <div className="resource-actions">
        <button className="chip" type="button" disabled={!draft.trim()} onClick={copy}>Copy draft</button>
        {notice && <span role="status">{notice}</span>}
      </div>
    </div>
  );
}

function ReplyResources({ reply }: { reply: ChatReply }) {
  return (
    <>
      {reply.draft && <MessageDraft text={reply.draft} />}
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
type Thread = { messages: Message[]; sessionId: string | null; failedTurn: { turn: Turn; detail?: string } | null };
const emptyThread = (): Thread => ({ messages: [], sessionId: null, failedTurn: null });

function isDomain(value: unknown): value is Domain {
  return supportAreas.some((item) => item.id === value);
}

export default function Home() {
  const [light, setLight] = useState(false);
  const [current, setCurrent] = useState<ThreadKey>("general");
  const [threads, setThreads] = useState<Partial<Record<ThreadKey, Thread>>>({});
  const [draft, setDraft] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [activeCrisis, setActiveCrisis] = useState<ChatReply | null>(null);
  const [listening, setListening] = useState(false);
  const [readingId, setReadingId] = useState<number | null>(null);
  const [readNotice, setReadNotice] = useState("");

  const dialogRef = useRef<HTMLDialogElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const threadsRef = useRef(threads); // latest threads for async code
  const messageId = useRef(0);
  const requestInProgress = useRef(false);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  const thread = threads[current] ?? emptyThread();
  const { messages, failedTurn } = thread;
  const hasConversation = messages.length > 0;
  const selected = current === "general" ? null : current;
  const selectedAgent = getSupportArea(selected);
  const lastMessage = messages.at(-1);
  const lastReply = lastMessage?.role === "assistant" ? lastMessage.reply : undefined;
  const replyWithChoices = activeCrisis ?? lastReply;
  const quickReplies = replyWithChoices?.quick_replies?.filter((text) =>
    replyWithChoices.actions?.[text] !== "start_over" && normalizeReply(text) !== "start over",
  ) ?? [];

  useEffect(() => {
    const log = logRef.current;
    log?.scrollTo({ top: log.scrollHeight });
  }, [messages, busy, failedTurn, current]);

  useEffect(() => () => {
    if (utteranceRef.current) {
      utteranceRef.current = null;
      window.speechSynthesis.cancel();
    }
  }, []);

  function stopReading() {
    if (!utteranceRef.current) return;
    utteranceRef.current = null;
    setReadingId(null);
    window.speechSynthesis.cancel();
  }

  function readReply(id: number, text: string) {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
      setReadNotice("Read aloud is unavailable in this browser.");
      return;
    }
    stopReading();
    setReadNotice("");
    if (readingId === id) return;

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = document.documentElement.lang;
    utteranceRef.current = utterance;
    setReadingId(id);
    const finish = () => {
      if (utteranceRef.current !== utterance) return;
      utteranceRef.current = null;
      setReadingId(null);
    };
    utterance.onend = finish;
    utterance.onerror = () => {
      if (utteranceRef.current !== utterance) return;
      setReadNotice("This reply couldn’t be read aloud.");
      finish();
    };
    try {
      window.speechSynthesis.speak(utterance);
    } catch {
      setReadNotice("This reply couldn’t be read aloud.");
      finish();
    }
  }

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
    if (requestInProgress.current || activeCrisis || listening) return;

    stopReading();
    setCurrent(nextArea.id);
    // First visit to a tab: greet with the topic's own question and starter chips.
    if (!threadsRef.current[nextArea.id]?.messages.length) {
      const intro: Message = {
        id: nextId(),
        role: "assistant",
        reply: {
          text: `Hi, I’m ${nextArea.agentName}. ${nextArea.prompt}`,
          reply_type: "followup",
          domain: nextArea.id,
          quick_replies: nextArea.options,
        },
      };
      updateThread(nextArea.id, (t) => ({ ...t, messages: [intro] }));
    }
    if (carry) void sendMessage({ text: carry, domain: nextArea.id }, nextArea.id);
    else chatInputRef.current?.focus({ preventScroll: true });
  }

  async function sendMessage(turn: Turn, key: ThreadKey = current, retry = false) {
    if ((!turn.text && !turn.attachments?.length) || requestInProgress.current || listening) return;

    requestInProgress.current = true;
    setBusy(true);
    stopReading();
    setReadNotice("");
    updateThread(key, (t) => ({
      ...t,
      failedTurn: null,
      messages: retry ? t.messages : [...t.messages, {
        id: nextId(), role: "student", text: turn.text, attachmentNames: turn.attachments?.map((file) => file.name),
      }],
    }));

    try {
      const before = threadsRef.current[key] ?? emptyThread();
      const previous = activeCrisis ?? before.messages.findLast((m) => m.role === "assistant")?.reply;
      let reply: ChatReply;

      if (supportApiUrl) {
        const attachments = turn.attachments?.length ? await Promise.all(turn.attachments.map(encodeAttachment)) : undefined;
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
          body: JSON.stringify({ session_id: sessionId, message: turn.text, selected_domain: turn.domain, attachments }),
        }, attachments ? 45_000 : undefined);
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
    } catch (error) {
      const detail = error instanceof SupportApiError ? error.detail : undefined;
      updateThread(key, (t) => ({ ...t, failedTurn: { turn, detail } }));
    } finally {
      requestInProgress.current = false;
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
    if ((!text && !files.length) || requestInProgress.current) return;

    setDraft("");
    setFiles([]);
    chatInputRef.current?.focus({ preventScroll: true });
    void sendMessage({ text, domain: selected, attachments: files });
  }

  function handleQuickReply(text: string) {
    const value = replyWithChoices?.actions?.[text];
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
    void sendMessage({ text, domain: selected });
  }

  return (
    <div className="site" data-theme={light ? "light" : "dark"}>
      <header className="site-header">
        <div className="site-brand">
          <Image src={sahayLogo} alt="" width={42} height={42} loading="eager" unoptimized />
          <span>Sahay</span>
        </div>
        <div className="site-actions">
          <button className="icon-button" type="button" aria-label={light ? "Switch to dark mode" : "Switch to light mode"} title={light ? "Dark mode" : "Light mode"} onClick={() => setLight(!light)}>
            <Icon name={light ? "sun" : "moon"} />
          </button>
          <a className="icon-button icon-button--emergency" href={phoneLink(counsellingPhone)} aria-label="Call a Tele-MANAS counsellor in India" title="Call a Tele-MANAS counsellor">
            <Icon name="phone" />
          </a>
        </div>
      </header>

      <main className={`welcome${hasConversation ? " welcome--chat" : ""}`} aria-label="Sahay student support">
        {!hasConversation && (
          <>
            <h1>What would you like help with?</h1>
            <AgentPicker onSelect={openArea} disabled={listening} />
          </>
        )}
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
        {hasConversation && (
          <div className="chat-log" ref={logRef} role="log" aria-label="Conversation" tabIndex={0}>
            {messages.map((message) => {
              if (message.role === "student") {
                return (
                  <div className="message message--student" key={message.id}>
                    <span className="message-author">You</span>
                    {message.text && <p className="bubble">{message.text}</p>}
                    {message.attachmentNames?.map((name, index) => (
                      <span key={`${name}-${index}`} className="composer-file"><Icon name="attach" /> <span title={name}>{name}</span></span>
                    ))}
                  </div>
                );
              }

              const agent = selectedAgent ?? getSupportArea(message.reply.domain);
              return (
                <div className="message message--assistant" key={message.id}>
                  <AgentAvatar agent={agent} />
                  <div className="message-content">
                    <div className="reply-heading">
                      <span className="message-author"><strong>{agent?.agentName ?? "Sahay"}</strong>{agent && <> <span className="reply-topic">{agent.label}</span></>}</span>
                      <button className="read-reply" type="button" aria-label={readingId === message.id ? "Stop reading" : "Read reply aloud"} title={readingId === message.id ? "Stop reading" : "Read reply aloud"} disabled={listening} onClick={() => readReply(message.id, message.reply.text)}>
                        <Icon name={readingId === message.id ? "stop" : "speaker"} />
                      </button>
                    </div>
                    <p className="bubble">{message.reply.text}</p>
                    <ReplyResources reply={message.reply} />
                  </div>
                </div>
              );
            })}
            {!busy && quickReplies.length > 0 && (
              <div className="quick-replies" aria-label="Suggested replies">
                {quickReplies.map((text, index) => <button className="chip" type="button" key={`${text}-${index}`} disabled={listening} onClick={() => handleQuickReply(text)}>{text}</button>)}
              </div>
            )}
            {busy && (
              <div className="message message--assistant message--thinking" role="status">
                <AgentAvatar agent={selectedAgent} thinking />
                <p><span className="typing-dots" aria-hidden="true"><i /><i /><i /></span> {selectedAgent?.agentName ?? "Sahay"} is replying…</p>
              </div>
            )}
            {failedTurn && !busy && (
              <div className="chat-status" role="alert">
                {failedTurn.detail ?? "Your message couldn’t be completed."}
                {!failedTurn.detail && <button className="chip" type="button" disabled={listening} onClick={() => sendMessage(failedTurn.turn, current, true)}>Try again</button>}
              </div>
            )}
          </div>
        )}
        {hasConversation && (
          <p className="composer-note">{readNotice && <span role="status">{readNotice} </span>}{!supportApiUrl && "Preview chat. "}No sign-in required. <button type="button" onClick={() => dialogRef.current?.showModal()}>Need urgent help?</button></p>
        )}
        <Composer draft={draft} setDraft={setDraft} files={files} setFiles={setFiles} onSend={handleSubmit} busy={busy} welcome={!hasConversation} inputRef={chatInputRef} attachmentsEnabled={Boolean(supportApiUrl)} onDictationStart={stopReading} listening={listening} setListening={setListening} />
      </main>

      <dialog ref={dialogRef} className="help-dialog" aria-labelledby="help-title">
        <div className="help-heading">
          <span className="avatar avatar--large"><Icon name="phone" /></span>
          <form method="dialog"><button className="icon-button" type="submit" aria-label="Close help"><Icon name="close" /></button></form>
        </div>
        <h2 id="help-title">About Sahay</h2>
        <p>Sahay helps you find the right kind of student support. Choose a topic or start by telling us what’s on your mind.</p>
        <p>{supportApiUrl ? "You’re chatting with automated support. For professional advice, reach out to your university’s support team." : "This preview uses scripted replies. Your messages stay in this tab and are cleared when you reload."}</p>
        <section className="help-urgent">
          <h3>Need urgent help?</h3>
          <p>{emergencyMessage}</p>
          <a href={phoneLink(counsellingPhone)}>Call Tele-MANAS counselling in India ({counsellingPhone})</a>
          <a href="https://www.who.int/news-room/questions-and-answers/item/suicide" target="_blank" rel="noreferrer">Emergency guidance from WHO</a>
        </section>
      </dialog>
    </div>
  );
}
