import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config.loader import load_config
from app.executor.manager import ExecutorManager
from app.api.routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Loading configuration...")
    config = load_config()
    app.state.manager = ExecutorManager(config)
    logger.info("PriorityFlow started with pool: %s v%s", config.name, config.version)

    # Try to init DB (non-fatal if unavailable)
    try:
        from app.db.database import init_db
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.warning("Database init failed (continuing without DB): %s", e)

    yield

    # Shutdown
    logger.info("Shutting down PriorityFlow...")
    app.state.manager.shutdown()


app = FastAPI(
    title="PriorityFlow",
    description="Policy-Driven Task Prioritization & Execution Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "ok"}
