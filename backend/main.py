"""FastAPI application for Wi-Fi RTLS."""
from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import config
from backend.collector import MQTTCollector, RSSIStore
from backend.database import Database
from backend.engine import estimate_position
from backend.models import Position, RSSIMeasurement, SystemStatus
from backend.smoother import PositionSmoother
from backend.watchdog import build_ap_status

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("rtls")

store = RSSIStore()
db = Database()
collector = MQTTCollector(store)
smoother = PositionSmoother()
positions: dict[str, Position] = {}
start_ts = time.time()
processor_task: asyncio.Task | None = None
main_loop: asyncio.AbstractEventLoop | None = None


class WebSocketHub:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, payload: dict) -> None:
        async with self._lock:
            sockets = list(self._connections)
        dead = []
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:
                dead.append(websocket)
        if dead:
            async with self._lock:
                for websocket in dead:
                    self._connections.discard(websocket)


hub = WebSocketHub()


def on_sample_from_mqtt(sample: RSSIMeasurement) -> None:
    if main_loop and main_loop.is_running():
        asyncio.run_coroutine_threadsafe(db.save_sample(sample), main_loop)


async def processor() -> None:
    while True:
        try:
            now = time.time()
            for client_mac, aggregated in store.aggregated().items():
                pos = estimate_position(client_mac, aggregated, now)
                if pos is None:
                    continue
                pos = smoother.apply(pos)
                positions[client_mac] = pos
                await db.save_position(pos)
                await hub.broadcast({"type": "position", "position": pos.model_dump(), "data": pos.model_dump()})
            smoother.cleanup()
            await asyncio.sleep(config.PROCESS_INTERVAL_SEC)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Position processor error")
            await asyncio.sleep(1.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global processor_task, main_loop
    config.ensure_dirs()
    main_loop = asyncio.get_running_loop()
    await db.connect()
    collector.set_sample_callback(on_sample_from_mqtt)
    collector.start()
    processor_task = asyncio.create_task(processor())
    log.info("RTLS backend started")
    try:
        yield
    finally:
        if processor_task:
            processor_task.cancel()
            try:
                await processor_task
            except asyncio.CancelledError:
                pass
        collector.stop()
        await db.close()
        log.info("RTLS backend stopped")


app = FastAPI(title="Wi-Fi RTLS", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "frontend")), name="static")


@app.get("/")
async def index():
    return FileResponse(config.BASE_DIR / "frontend" / "index.html")


@app.get("/api/config")
async def api_config():
    return {
        "room": {"width_m": config.ROOM_WIDTH_M, "height_m": config.ROOM_HEIGHT_M},
        "aps": [ap.__dict__ for ap in config.get_access_points().values()],
        "columns": config.COLUMNS,
        "stairs": config.STAIRS,
        "floorplan_url": config.FLOORPLAN_URL,
        "rssi": {"tx_power_dbm": config.TX_POWER_DBM, "path_loss_n": config.PATH_LOSS_N},
    }


@app.get("/api/status", response_model=SystemStatus)
async def api_status():
    return SystemStatus(
        broker_connected=collector.connected,
        mqtt_host=config.MQTT_HOST,
        mqtt_port=config.MQTT_PORT,
        mqtt_topic=config.MQTT_TOPIC,
        active_aps=build_ap_status(store.ap_stats()),
        clients_tracked=store.client_count(),
        positions_cached=len(positions),
        uptime_sec=time.time() - start_ts,
    )


@app.get("/api/positions")
async def api_positions():
    return {mac: pos.model_dump() for mac, pos in positions.items()}


@app.get("/api/track/{client_mac}")
async def api_track(client_mac: str, limit: int = 500):
    return await db.get_track(client_mac, limit)


@app.post("/api/ingest")
async def api_ingest(sample: RSSIMeasurement):
    store.add(sample)
    await db.save_sample(sample)
    return {"ok": True}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await hub.connect(websocket)
    try:
        await websocket.send_json({
            "type": "snapshot",
            "positions": {mac: pos.model_dump() for mac, pos in positions.items()},
        })
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=config.HOST, port=config.PORT, reload=False)
