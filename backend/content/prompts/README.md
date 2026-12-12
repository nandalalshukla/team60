# Prompts

Each `.md` file here is the **system prompt** for one LLM job. Edit the text and restart
the server; no code changes needed.

| File | Job | Placeholders you can use |
|---|---|---|
| `router.md` | classify the message into domain / sub-category / slots | `{bot_name}` `{university}` `{catalog}` `{departments}` `{info_topics}` `{state}` |
| `safety.md` | crisis check: none / concern / crisis | `{bot_name}` `{university}` |
| `reply.md` | write the short reply to the student | `{bot_name}` `{university}` `{facts}` `{tone}` |

Rules:
- Placeholders are written `{name}` and are filled in by the backend. A placeholder that is not
  in the table above stops the server at startup with a clear error.
- To write a literal brace, double it: `{{` and `}}`.
- The student's message and recent conversation are added automatically after the system prompt.
- The output format (JSON fields) is enforced by code (`app/pipeline/router.py`), so the prompt
  does not need to describe the JSON.
