import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.auth.deps import CurrentUser
from app.auth.network import LocalNetworkOnly
from app.auth.router import router as auth_router
from app.auth.router import users_router
from app.config import get_settings
from app.db import init_db
from app.modules import MODULES, ModuleInfo
from app.modules.dating.router import router as dating_router
from app.modules.earn import reminder as honeygain_reminder
from app.modules.earn.router import router as earn_router
from app.modules.economy import prices as holding_prices
from app.modules.economy.router import router as economy_router
from app.modules.electricity.router import router as electricity_router
from app.modules.files import project_docs
from app.modules.files.router import router as files_router
from app.modules.home.router import router as home_router
from app.modules.network import monitor as network_monitor
from app.modules.network.router import router as network_router
from app.modules.poker.router import router as poker_router
from app.modules.scores.router import router as scores_router
from app.modules.security import scheduler
from app.modules.security.router import router as security_router
from app.modules.tetris.router import router as tetris_router
from app.modules.trading import watcher as trading_watcher
from app.modules.trading.router import router as trading_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    project_docs.sync()
    settings = get_settings()
    tasks = []
    if settings.security_schedule:
        tasks.append(asyncio.create_task(scheduler.loop()))
    if settings.network_monitor:
        tasks.append(asyncio.create_task(network_monitor.loop()))
    if settings.trading_watcher:
        tasks.append(asyncio.create_task(trading_watcher.loop()))
    if settings.honeygain_reminder:
        tasks.append(asyncio.create_task(honeygain_reminder.loop()))
    if settings.holding_prices:
        tasks.append(asyncio.create_task(holding_prices.loop()))
    yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title="Blueberry Home",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(LocalNetworkOnly)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(dating_router)
app.include_router(earn_router)
app.include_router(economy_router)
app.include_router(electricity_router)
app.include_router(files_router)
app.include_router(home_router)
app.include_router(network_router)
app.include_router(poker_router)
app.include_router(scores_router)
app.include_router(security_router)
app.include_router(tetris_router)
app.include_router(trading_router)


@app.get("/api/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/modules", tags=["meta"])
def modules(user: CurrentUser) -> list[ModuleInfo]:
    return [m for m in MODULES if user.is_owner or not m.owner_only]
