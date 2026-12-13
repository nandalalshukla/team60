"""Validate chat attachments and prepare inline parts for Gemini."""

import base64

from app.api.schemas import MAX_ATTACHMENT_BYTES, ChatAttachment

_MEDIA_SIGNATURES = {
    "application/pdf": b"%PDF-",
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/webp": b"RIFF",
}


def attachment_parts(attachments: list[ChatAttachment]) -> list[dict[str, str]]:
    parts = []
    total = 0
    for attachment in attachments:
        try:
            data = base64.b64decode(attachment.data, validate=True)
        except ValueError as exc:
            raise ValueError("One of the attachments could not be read.") from exc
        total += len(data)
        if not data or total > MAX_ATTACHMENT_BYTES:
            raise ValueError("Attach up to 3 MB of files per message.")

        mime = attachment.mime_type
        if mime == "text/plain":
            try:
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise ValueError("Text attachments must use UTF-8 encoding.") from exc
            if not content.strip() or "\x00" in content:
                raise ValueError("The text attachment is empty or invalid.")
            if len(content) > 20_000:
                raise ValueError("Text attachments can contain up to 20,000 characters each.")
            parts.append({"type": "text", "text": content})
            continue

        if not data.startswith(_MEDIA_SIGNATURES[mime]) or (mime == "image/webp" and data[8:12] != b"WEBP"):
            raise ValueError("An attachment does not match its image or PDF format.")
        parts.append({"type": "file" if mime == "application/pdf" else "image", "mime_type": mime, "base64": attachment.data})
    return parts
