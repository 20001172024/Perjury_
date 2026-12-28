"""Web server: REST for commands, one WebSocket for the live picture."""

import asyncio
import csv
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api.session import SPEEDS, Session
from sim.scenarios import SCENARIOS
from sim.topology import SEGMENTS

ROOT = Path(__file__).parent.parent
DIST = ROOT / "web" / "dist"
RESULTS = ROOT / "eval" / "results"


class Settings(BaseModel):
    seed: int = Field(7, ge=0, le=999_999)
    loss: float = Field(0.01, ge=0, le=0.05)
    awareness: float = Field(0.0, ge=0, le=1)


class Control(BaseModel):
    running: bool | None = None
    speed: int | None = None


class AttackChoice(BaseModel):
    scenario: str
    device: str | None = None
    secret: bool = False


class Hub:
    """Holds the live session and everyone watching it."""

    def __init__(self) -> None:
        self.session = Session()
        self.watchers: set[WebSocket] = set()

    async def broadcast(self) -> None:
        message = json.dumps(self.session.snapshot())
        for socket in list(self.watchers):
            try:
                await asyncio.wait_for(socket.send_text(message), timeout=2)
            except Exception:  # a closed or stuck tab must not stop the others
                self.watchers.discard(socket)

    async def run_clock(self) -> None:
        while True:
            await asyncio.sleep(1 / self.session.speed)
            if self.session.running:
                self.session.step()
                await self.broadcast()


hub = Hub()


@asynccontextmanager
async def lifespan(_: FastAPI):
    clock = asyncio.create_task(hub.run_clock())
    yield
    clock.cancel()


app = FastAPI(title="Perjury", lifespan=lifespan, docs_url=None, redoc_url=None)


def known_device(device: str) -> str:
    if device not in SEGMENTS:
        raise HTTPException(404, f"No device called {device}.")
    return device


@app.get("/api/options")
def options() -> dict:
    return {
        "devices": [{"id": d, "segment": s} for d, s in SEGMENTS.items()],
        "attacks": [{"id": k, "title": s.title, "summary": s.summary, "attackers": s.attackers}
                    for k, s in SCENARIOS.items()],
        "speeds": SPEEDS,
    }


@app.get("/api/results")
def results() -> dict:
    """Benchmark numbers, read from the files the benchmark wrote. Never typed in."""
    try:
        meta = json.loads((RESULTS / "meta.json").read_text())
        with (RESULTS / "summary.csv").open() as file:
            return {"meta": meta, "rows": list(csv.DictReader(file))}
    except FileNotFoundError:
        return {"meta": None, "rows": []}


@app.get("/api/device/{device}")
def device_file(device: str) -> dict:
    return hub.session.case_file(known_device(device))


@app.post("/api/reset")
async def reset(settings: Settings) -> dict:
    hub.session.running = False
    hub.session.reset(settings.seed, settings.loss, settings.awareness)
    await hub.broadcast()
    return {"ok": True}


@app.post("/api/control")
async def control(change: Control) -> dict:
    if change.speed is not None:
        if change.speed not in SPEEDS:
            raise HTTPException(422, f"Speed must be one of {SPEEDS}.")
        hub.session.speed = change.speed
    if change.running is not None:
        hub.session.running = change.running
    await hub.broadcast()
    return {"ok": True}


@app.post("/api/attack")
async def attack(choice: AttackChoice) -> dict:
    """Starts a round. The reply never repeats the choice, in case it is a secret."""
    if choice.scenario not in SCENARIOS:
        raise HTTPException(422, "Unknown attack.")
    if choice.device:
        known_device(choice.device)
    hub.session.attack(choice.scenario, choice.device, choice.secret)
    await hub.broadcast()
    return {"ok": True}


@app.post("/api/reveal")
async def reveal() -> dict:
    if not hub.session.reveal():
        raise HTTPException(409, "The verdict is not in yet.")
    await hub.broadcast()
    return {"ok": True}


@app.post("/api/release/{device}")
async def release(device: str) -> dict:
    if not hub.session.release(known_device(device)):
        raise HTTPException(409, f"{device} is not in the decoy network.")
    await hub.broadcast()
    return {"ok": True}


@app.websocket("/ws")
async def live(socket: WebSocket) -> None:
    await socket.accept()
    await socket.send_text(json.dumps(hub.session.snapshot()))
    hub.watchers.add(socket)
    try:
        while True:
            await socket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.watchers.discard(socket)


if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
else:
    @app.get("/")
    def not_built() -> PlainTextResponse:
        return PlainTextResponse("The interface is not built. Run: python run.py", 503)
