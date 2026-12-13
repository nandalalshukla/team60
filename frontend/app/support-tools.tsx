import { useRef, useState } from "react";
import { SupportApiError, supportAction, type HandoffDraft, type ResourceDomain, type ResourceSearch } from "./support";

type EmailStatus = "idle" | "sending" | "sent" | "unconfirmed";

export function LetterEditor({ name, draft, sessionId }: { name: string; draft: HandoffDraft; sessionId: string }) {
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [emailStatus, setEmailStatus] = useState<EmailStatus>("idle");
  const operationId = useRef("");
  const reviewed = { contact_id: draft.contact_id, subject: subject.trim(), body: body.trim() };
  const isFilled = Boolean(reviewed.subject && reviewed.body);

  async function download(kind: "pdf" | "docx") {
    if (!isFilled || busy) return;
    setBusy(true);
    setNotice("");
    try {
      const response = await supportAction(sessionId, `letter/${kind}`, reviewed);
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `support-letter.${kind}`;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setNotice(error instanceof SupportApiError ? error.message : "Unable to download this letter. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function email(checkStatus = false) {
    if (busy || (!checkStatus && (!isFilled || !confirmed || !draft.email_to || emailStatus !== "idle"))) return;
    setBusy(true);
    setNotice("");
    try {
      if (!operationId.current) operationId.current = crypto.randomUUID();
      const response = checkStatus
        ? await supportAction(sessionId, `email/${operationId.current}`)
        : await supportAction(sessionId, "email", {
          ...reviewed,
          recipient: draft.email_to,
          operation_id: operationId.current,
          confirmed: true,
        });
      const receipt: { status: Exclude<EmailStatus, "idle"> } = await response.json();
      setEmailStatus(receipt.status);
    } catch (error) {
      if (!checkStatus && error instanceof SupportApiError && error.status < 500) {
        setNotice(error.message);
        setConfirmed(false);
      } else {
        setEmailStatus("unconfirmed");
        setNotice(checkStatus ? "No confirmed delivery was found." : "The server did not confirm delivery. Check the email status.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="support-tool">
      <summary>Prepare a letter or email</summary>
      <div className="letter-editor">
        <p>Letter for <strong>{name}</strong>. Add the details you want to share before downloading or sending.</p>
        <label>Subject<input value={subject} maxLength={150} disabled={busy || emailStatus !== "idle"} onChange={(event) => {
          setSubject(event.target.value);
          setConfirmed(false);
        }} /></label>
        <label>Message<textarea rows={8} value={body} maxLength={6000} disabled={busy || emailStatus !== "idle"} onChange={(event) => {
          setBody(event.target.value);
          setConfirmed(false);
        }} /></label>
        <div className="tool-actions">
          <button className="chip" type="button" disabled={busy || !isFilled} onClick={() => download("pdf")}>Download PDF</button>
          <button className="chip" type="button" disabled={busy || !isFilled} onClick={() => download("docx")}>Download Word</button>
        </div>
        {draft.email_to && emailStatus === "idle" && (
          <>
            <label className="email-confirm">
              <input type="checkbox" checked={confirmed} disabled={busy} onChange={(event) => setConfirmed(event.target.checked)} />
              <span>I approve sending this message to <strong>{draft.email_to}</strong>.</span>
            </label>
            <button className="chip" type="button" disabled={busy || !confirmed || !isFilled} onClick={() => email()}>Send email</button>
          </>
        )}
        {emailStatus === "sent" && <p role="status">The mail server accepted your message.</p>}
        {(emailStatus === "sending" || emailStatus === "unconfirmed") && (
          <>
            <p role="status">{emailStatus === "sending" ? "The email is being sent." : "Email delivery hasn’t been confirmed."}</p>
            <button className="chip" type="button" disabled={busy} onClick={() => email(true)}>Check email status</button>
          </>
        )}
        {notice && <p role="alert">{notice}</p>}
      </div>
    </details>
  );
}

export function DirectorySearch({ sessionId, domain, initialResult }: {
  sessionId: string | null;
  domain: ResourceDomain;
  initialResult?: ResourceSearch | null;
}) {
  const [result, setResult] = useState<ResourceSearch | null>(initialResult ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function search() {
    if (!sessionId) return;
    setBusy(true);
    setError("");
    try {
      const response = await supportAction(sessionId, `resources/${domain}`);
      setResult(await response.json());
    } catch (error) {
      setError(error instanceof SupportApiError ? error.message : "Unable to look up resources. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="resource" aria-label="Online campus resources">
      {result ? <h3>Online campus resources</h3> : (
        <button className="chip" type="button" disabled={busy} onClick={search}>
          {busy ? "Looking up resources…" : "Find online resources"}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
      {result && (
        <div role="status">
          {result.web_status === "unavailable" && <p>Web lookup is unavailable. Showing links from the campus directory.</p>}
          {result.web_status === "off" && <p>Showing links from the campus directory.</p>}
          {result.resources.length ? <ul className="directory-links">
            {result.resources.filter((entry) => /^https:\/\/maps\.google\.com(?:\/|\?)/i.test(entry.url)).map((entry) => (
              <li key={entry.url}>
                <a href={entry.url} target="_blank" rel="noreferrer">{entry.title}</a>
                {entry.found_online && <small>Found in web search</small>}
              </li>
            ))}
          </ul> : <p>The campus directory has no online links for this topic.</p>}
        </div>
      )}
    </section>
  );
}
