"use client";

import { useEffect, useRef, useState, type Dispatch, type FormEvent, type RefObject, type SetStateAction } from "react";
import { attachmentAccept, attachmentType, maxAttachmentBytes, maxAttachmentCount } from "./attachments";
import { Icon } from "./icons";

type Recognition = {
  lang: string;
  onresult: ((event: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};

type RecognitionWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};

export function Composer({ draft, setDraft, files, setFiles, onSend, busy, welcome, inputRef, attachmentsEnabled, onDictationStart, listening, setListening }: {
  draft: string;
  setDraft: Dispatch<SetStateAction<string>>;
  files: File[];
  setFiles: (files: File[]) => void;
  onSend: (event: FormEvent<HTMLFormElement>) => void;
  busy: boolean;
  welcome: boolean;
  inputRef: RefObject<HTMLInputElement | null>;
  attachmentsEnabled: boolean;
  onDictationStart: () => void;
  listening: boolean;
  setListening: Dispatch<SetStateAction<boolean>>;
}) {
  const [fileNotice, setFileNotice] = useState("");
  const [voiceNotice, setVoiceNotice] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<Recognition | null>(null);
  const prompt = welcome ? "Or type your question…" : "Write a message…";
  const notices = [fileNotice, voiceNotice].filter(Boolean).join(" ");
  const status = listening
    ? "Listening… Your browser may process audio online."
    : notices || (files.length ? "Files are sent to Gemini when you send this message." : "");

  useEffect(() => () => {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    recognition?.abort();
  }, []);

  function attach(chosen: FileList | null) {
    const next = [...files];
    let notice = "";
    let bytes = next.reduce((total, file) => total + file.size, 0);
    for (const file of Array.from(chosen ?? [])) {
      if (next.some((picked) => picked.name === file.name && picked.size === file.size && picked.lastModified === file.lastModified)) continue;
      if (!attachmentType(file) || !file.size) {
        notice = "Choose a non-empty PDF, TXT, Markdown, CSV, JPEG, PNG, or WebP file.";
        continue;
      }
      if (next.length >= maxAttachmentCount || bytes + file.size > maxAttachmentBytes) {
        notice = "You can attach up to 3 files totaling 3 MB.";
        continue;
      }
      next.push(file);
      bytes += file.size;
    }
    setFiles(next);
    setFileNotice(notice);
  }

  function dictate() {
    const current = recognitionRef.current;
    if (current) {
      try { current.stop(); } catch { /* Already ending. */ }
      return;
    }

    const browser = window as RecognitionWindow;
    const SpeechRecognition = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setVoiceNotice("Voice typing is unavailable in this browser.");
      return;
    }

    const recognition = new SpeechRecognition();
    recognitionRef.current = recognition;
    recognition.lang = document.documentElement.lang || "en-IN";
    let heardSpeech = false;
    const finish = () => {
      if (recognitionRef.current !== recognition) return;
      recognitionRef.current = null;
      setListening(false);
    };
    recognition.onend = () => {
      if (recognitionRef.current === recognition && !heardSpeech) {
        setVoiceNotice("No speech was recognized. Try again or type your message.");
      }
      finish();
    };
    recognition.onresult = ({ results, resultIndex }) => {
      if (recognitionRef.current !== recognition) return;
      const transcript = Array.from(results).slice(resultIndex).map((result) => result[0].transcript).join(" ").trim();
      if (transcript) {
        heardSpeech = true;
        setDraft((previous) => [previous.trimEnd(), transcript].filter(Boolean).join(" ").slice(0, 1000));
      }
    };
    recognition.onerror = ({ error }) => {
      if (recognitionRef.current !== recognition) return;
      setVoiceNotice(error === "not-allowed" || error === "service-not-allowed"
        ? "Allow microphone access to use voice typing."
        : "Voice typing couldn’t hear you. Try again or type your message.");
      finish();
    };

    try {
      onDictationStart();
      setVoiceNotice("");
      setListening(true);
      recognition.start();
    } catch {
      finish();
      setVoiceNotice("Voice typing couldn’t start. Try again or type your message.");
    }
  }

  return (
    <div className="prompt-composer">
      {files.length > 0 && (
        <ul className="composer-files" aria-label="Files to send">
          {files.map((file, index) => (
            <li className="composer-file" key={`${file.name}-${index}`}>
              <Icon name="attach" /> <span title={file.name}>{file.name}</span>
              <button type="button" aria-label={`Remove ${file.name}`} onClick={() => {
                setFiles(files.filter((_, position) => index !== position));
                setFileNotice("");
              }}><Icon name="close" /></button>
            </li>
          ))}
        </ul>
      )}
      {status && <p className="composer-status" role="status">{status}</p>}
      <form className="composer composer--welcome" onSubmit={(event) => {
        if (busy || recognitionRef.current) event.preventDefault();
        else {
          setFileNotice("");
          setVoiceNotice("");
          onSend(event);
        }
      }}>
        <span className="composer-surface" aria-hidden="true" />
        <input ref={picker} type="file" accept={attachmentAccept} multiple hidden onChange={(event) => {
          attach(event.currentTarget.files);
          event.currentTarget.value = "";
        }} />
        <button className="composer-tool" type="button" aria-label="Attach files or images" title="Attach files or images" disabled={busy || listening} onClick={() => {
          if (attachmentsEnabled) picker.current?.click();
          else setFileNotice("Attachments are available when the chat server is connected.");
        }}><Icon name="attach" /></button>
        <input ref={inputRef} aria-label={prompt} placeholder={prompt} value={draft} maxLength={1000} onChange={(event) => setDraft(event.target.value)} autoComplete="off" />
        <button className="composer-tool" type="button" aria-label={listening ? "Stop dictation" : "Dictate a message"} title={listening ? "Stop dictation" : "Dictate a message. Your browser may process audio online."} aria-pressed={listening} disabled={busy} onClick={dictate}>
          <Icon name={listening ? "stop" : "mic"} />
        </button>
        <button type="submit" aria-label={welcome ? "Start chat" : "Send message"} disabled={busy || listening || (!draft.trim() && !files.length)}>
          <Icon name={welcome ? "search" : "arrow"} />
        </button>
      </form>
    </div>
  );
}
