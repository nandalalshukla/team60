"""FastAPI entry point.  Run:  uv run uvicorn app.main:app --reload --port 8000"""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.checks import content_warnings
from app.core.config import Settings, get_settings
from app.core.content import load_content
from app.core.demo import DemoCache
from app.core.llm import LLMServices
from app.core.ratelimit import RateLimiter
from app.db.pool import make_pool
from app.db.repo import Repo
from app.pipeline.orchestrator import Pipeline
from app.pipeline.retrieval import FastEmbedEmbeddings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("backend")


async def cleanup_loop(repo: Repo, ttl_hours: int) -> None:
    """FR-06: delete sessions (and their messages, via CASCADE) idle for 24 hours."""
    while True:
        try:
            n = await repo.delete_expired_sessions(ttl_hours)
            if n:
                log.info("deleted %d expired sessions", n)
        except Exception:
            log.warning("session cleanup failed", exc_info=True)
        await asyncio.sleep(30 * 60)


async def check_content(content, repo: Repo) -> None:
    """Log any mismatch between content/taxonomy.toml and the seeded DB (also in /api/health)."""
    try:
        for w in await content_warnings(content, repo):
            log.warning("content check: %s", w)
    except Exception:
        log.info("content check skipped: database not reachable yet")


def build_app(settings: Settings | None = None, *, llm: LLMServices | None = None, embeddings=None) -> FastAPI:
    """App factory: tests pass a fake LLM / no embeddings; production uses defaults."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = make_pool(settings.database_url or "postgresql://not-configured")
        # wait=False: start even if the DB is unreachable (offline demo replay).
        await pool.open(wait=False)
        repo = Repo(pool)
        emb = embeddings if embeddings is not None else FastEmbedEmbeddings(settings.embedding_model, settings.embedding_cache_dir)
        content = load_content(settings.content_dir)  # content/*.toml + prompts/*.md
        services = llm or LLMServices(settings, content)

        app.state.settings = settings
        app.state.repo = repo
        app.state.content = content
        app.state.llm = services
        app.state.pipeline = Pipeline(repo, services, settings, content, embeddings=emb or None)
        app.state.limiter = RateLimiter(settings.rate_limit_per_minute)
        app.state.demo = DemoCache(settings.demo_cache_path, settings.demo_mode)

        if isinstance(emb, FastEmbedEmbeddings):
            # Load/download the embedding model in the background so the first chat is fast.
            asyncio.get_running_loop().run_in_executor(None, emb._load)
        asyncio.create_task(check_content(content, repo))
        cleanup = asyncio.create_task(cleanup_loop(repo, settings.session_ttl_hours))
        log.info("%s backend ready (demo_mode=%s, llm=%s)", content.bot.brand.bot_name, settings.demo_mode, services.configured)
        yield
        cleanup.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup
        await pool.close()

    app = FastAPI(title="Student Support API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,  # NFR-10: only the frontend's domain
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.include_router(router)
    return app


app = build_app()
