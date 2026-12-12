"""List the Gemini models your GOOGLE_API_KEY can call, then test one tiny request.

    uv run python scripts/list_models.py                 # list text models
    uv run python scripts/list_models.py gemini-3.5-flash-lite  # also try a real call

Model names change often: use this to pick valid GEMINI_*_MODEL values.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from google import genai  # noqa: E402

from app.core.config import get_settings  # noqa: E402


def main() -> None:
    key = get_settings().google_api_key
    if not key:
        sys.exit("GOOGLE_API_KEY is not set in .env")
    client = genai.Client(api_key=key)

    print("Models that support generateContent:")
    for m in client.models.list():
        if "generateContent" in (m.supported_actions or []):
            print(f"  {m.name.removeprefix('models/'):<40} in={m.input_token_limit} out={m.output_token_limit}")

    if len(sys.argv) > 1:
        model = sys.argv[1]
        reply = client.models.generate_content(model=model, contents="Reply with the single word: ok")
        print(f"\nTest call to {model}: {reply.text!r}")


if __name__ == "__main__":
    main()
