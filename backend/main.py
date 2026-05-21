from __future__ import annotations

import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("APP_DB_PATH", BASE_DIR / "backend" / "config" / "app.db"))
FRPS_NAME = os.getenv("FRPS_NAME", "frps-server")
FRPS_PUBLIC_ADDR = os.getenv("FRPS_PUBLIC_ADDR", "127.0.0.1")
FRPC_SERVER_ADDR = os.getenv("FRPC_SERVER_ADDR", FRPS_PUBLIC_ADDR)
FRPS_BIND_PORT = int(os.getenv("FRPS_BIND_PORT", "7000"))
FRP_AUTH_TOKEN = os.getenv("FRP_AUTH_TOKEN", "test-token")
FRPC_WEB_SERVER_ADDR = os.getenv("FRPC_WEB_SERVER_ADDR", "127.0.0.1")
PORT_POOL_START = int(os.getenv("PORT_POOL_START", "6000"))
PORT_POOL_END = int(os.getenv("PORT_POOL_END", "6100"))
FRONTEND_DIST_PATH = Path(os.getenv("FRONTEND_DIST_PATH", BASE_DIR / "frontend" / "dist"))
CLIENT_OFFLINE_SECONDS = int(os.getenv("CLIENT_OFFLINE_SECONDS", "30"))


app = FastAPI(title="FrpCloud Mini", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

agent_connections: dict[str, WebSocket] = {}


class ClientPayload(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=80)
    token: str = Field(default="agent-token", min_length=1, max_length=128)
    frpcAdminUrl: str = Field(default="http://127.0.0.1:7401")
    frpcAdminUser: str = Field(default="admin")
    frpcAdminPassword: str = Field(default="admin")


class ProxyPayload(BaseModel):
    clientId: str
    name: str = Field(..., min_length=1, max_length=80)
    type: str = Field(default="tcp")
    localIP: str = Field(default="127.0.0.1")
    localPort: int = Field(..., ge=1, le=65535)
    remotePort: int | None = Field(default=None, ge=1, le=65535)


class AgentReport(BaseModel):
    clientId: str
    version: int
    status: str
    message: str = ""


class AgentHeartbeat(BaseModel):
    clientId: str
    currentVersion: int = 0
    frpcStatus: str = "unknown"


@contextmanager
def db() -> Any:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def now() -> int:
    return int(time.time())


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def init_db() -> None:
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS client_node (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                token TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'offline',
                config_version INTEGER NOT NULL DEFAULT 1,
                applied_version INTEGER NOT NULL DEFAULT 0,
                last_heartbeat INTEGER,
                last_report TEXT,
                frpc_admin_url TEXT NOT NULL,
                frpc_admin_user TEXT NOT NULL DEFAULT 'admin',
                frpc_admin_password TEXT NOT NULL DEFAULT 'admin',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS proxy_rule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id TEXT NOT NULL,
                name TEXT NOT NULL UNIQUE,
                type TEXT NOT NULL,
                local_ip TEXT NOT NULL,
                local_port INTEGER NOT NULL,
                remote_port INTEGER NOT NULL UNIQUE,
                enabled INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'pending',
                last_error TEXT,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                FOREIGN KEY(client_id) REFERENCES client_node(id)
            );

            CREATE TABLE IF NOT EXISTS port_pool (
                port INTEGER PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'free',
                proxy_id INTEGER,
                updated_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS operation_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                result TEXT NOT NULL,
                message TEXT,
                created_at INTEGER NOT NULL
            );
            """
        )
        timestamp = now()
        for port in range(PORT_POOL_START, PORT_POOL_END + 1):
            conn.execute(
                "INSERT OR IGNORE INTO port_pool (port, status, updated_at) VALUES (?, 'free', ?)",
                (port, timestamp),
            )
        seed_clients(conn)


def seed_clients(conn: sqlite3.Connection) -> None:
    timestamp = now()
    defaults = [
        ("client-a", "client-a", "agent-token-a", "http://127.0.0.1:7401"),
        ("client-b", "client-b", "agent-token-b", "http://127.0.0.1:7402"),
    ]
    for client_id, name, token, admin_url in defaults:
        conn.execute(
            """
            INSERT OR IGNORE INTO client_node
                (id, name, token, frpc_admin_url, frpc_admin_user, frpc_admin_password, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'admin', 'admin', ?, ?)
            """,
            (client_id, name, token, admin_url, timestamp, timestamp),
        )


def log_operation(
    conn: sqlite3.Connection,
    action: str,
    target_type: str,
    target_id: str,
    result: str,
    message: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO operation_log (action, target_type, target_id, result, message, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (action, target_type, target_id, result, message, now()),
    )


def normalize_client_status(client: dict[str, Any]) -> dict[str, Any]:
    last_heartbeat = client.get("last_heartbeat")
    if last_heartbeat and now() - int(last_heartbeat) <= CLIENT_OFFLINE_SECONDS:
        client["status"] = "online"
    elif client["id"] not in agent_connections:
        client["status"] = "offline"
    return client


def get_client(conn: sqlite3.Connection, client_id: str) -> dict[str, Any]:
    client = row_to_dict(conn.execute("SELECT * FROM client_node WHERE id = ?", (client_id,)).fetchone())
    if not client:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found")
    return normalize_client_status(client)


def allocate_port(conn: sqlite3.Connection, requested: int | None) -> int:
    if requested is not None:
        row = conn.execute("SELECT * FROM port_pool WHERE port = ?", (requested,)).fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Remote port is outside the configured port pool")
        if row["status"] != "free":
            raise HTTPException(status_code=409, detail="Remote port is already in use")
        return requested

    row = conn.execute("SELECT port FROM port_pool WHERE status = 'free' ORDER BY port LIMIT 1").fetchone()
    if not row:
        raise HTTPException(status_code=409, detail="No free remote port available")
    return int(row["port"])


async def notify_agent(client_id: str, version: int) -> None:
    websocket = agent_connections.get(client_id)
    if not websocket:
        return
    try:
        await websocket.send_json({"type": "CONFIG_UPDATED", "clientId": client_id, "version": version})
    except RuntimeError:
        agent_connections.pop(client_id, None)


def build_agent_config(conn: sqlite3.Connection, client_id: str, current_version: int) -> dict[str, Any]:
    client = get_client(conn, client_id)
    version = int(client["config_version"])
    proxies = [
        row_to_dict(row)
        for row in conn.execute(
            """
            SELECT * FROM proxy_rule
            WHERE client_id = ? AND enabled = 1
            ORDER BY id
            """,
            (client_id,),
        ).fetchall()
    ]
    return {
        "hasUpdate": version > current_version,
        "version": version,
        "server": {"addr": FRPC_SERVER_ADDR, "port": FRPS_BIND_PORT, "token": FRP_AUTH_TOKEN},
        "frpcWebServer": {
            "addr": FRPC_WEB_SERVER_ADDR,
            "port": int(client["frpc_admin_url"].rstrip("/").split(":")[-1]),
            "user": client["frpc_admin_user"],
            "password": client["frpc_admin_password"],
        },
        "proxies": [
            {
                "name": proxy["name"],
                "type": proxy["type"],
                "localIP": proxy["local_ip"],
                "localPort": proxy["local_port"],
                "remotePort": proxy["remote_port"],
            }
            for proxy in proxies
        ],
    }


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/api/clients")
def list_clients() -> dict[str, Any]:
    with db() as conn:
        clients = [
            normalize_client_status(row_to_dict(row))
            for row in conn.execute("SELECT * FROM client_node ORDER BY id").fetchall()
        ]
        return {"clients": clients}


@app.post("/api/clients")
def upsert_client(payload: ClientPayload) -> dict[str, Any]:
    timestamp = now()
    with db() as conn:
        conn.execute(
            """
            INSERT INTO client_node
                (id, name, token, frpc_admin_url, frpc_admin_user, frpc_admin_password, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                token = excluded.token,
                frpc_admin_url = excluded.frpc_admin_url,
                frpc_admin_user = excluded.frpc_admin_user,
                frpc_admin_password = excluded.frpc_admin_password,
                config_version = client_node.config_version + 1,
                updated_at = excluded.updated_at
            """,
            (
                payload.id,
                payload.name,
                payload.token,
                payload.frpcAdminUrl,
                payload.frpcAdminUser,
                payload.frpcAdminPassword,
                timestamp,
                timestamp,
            ),
        )
        log_operation(conn, "upsert", "client", payload.id, "success", "Client saved")
        client = get_client(conn, payload.id)
        return {"client": client}


@app.get("/api/proxies")
def list_proxies() -> dict[str, Any]:
    with db() as conn:
        proxies = [
            row_to_dict(row)
            for row in conn.execute(
                """
                SELECT proxy_rule.*, client_node.name AS client_name
                FROM proxy_rule
                JOIN client_node ON client_node.id = proxy_rule.client_id
                ORDER BY proxy_rule.id DESC
                """
            ).fetchall()
        ]
        return {"proxies": proxies}


@app.post("/api/proxies")
async def create_proxy(payload: ProxyPayload) -> dict[str, Any]:
    if payload.type != "tcp":
        raise HTTPException(status_code=400, detail="Only tcp proxies are supported in the classroom demo")

    timestamp = now()
    with db() as conn:
        get_client(conn, payload.clientId)
        remote_port = allocate_port(conn, payload.remotePort)
        try:
            cursor = conn.execute(
                """
                INSERT INTO proxy_rule
                    (client_id, name, type, local_ip, local_port, remote_port, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    payload.clientId,
                    payload.name,
                    payload.type,
                    payload.localIP,
                    payload.localPort,
                    remote_port,
                    timestamp,
                    timestamp,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=f"Proxy name or remote port already exists: {exc}") from exc

        proxy_id = cursor.lastrowid
        conn.execute(
            "UPDATE port_pool SET status = 'used', proxy_id = ?, updated_at = ? WHERE port = ?",
            (proxy_id, timestamp, remote_port),
        )
        conn.execute(
            "UPDATE client_node SET config_version = config_version + 1, updated_at = ? WHERE id = ?",
            (timestamp, payload.clientId),
        )
        client = get_client(conn, payload.clientId)
        log_operation(conn, "create", "proxy", str(proxy_id), "success", f"Allocated port {remote_port}")
        version = int(client["config_version"])

    await notify_agent(payload.clientId, version)
    return {"message": "Proxy created", "remotePort": remote_port, "clientVersion": version}


@app.delete("/api/proxies/{proxy_id}")
async def delete_proxy(proxy_id: int) -> dict[str, Any]:
    with db() as conn:
        proxy = row_to_dict(conn.execute("SELECT * FROM proxy_rule WHERE id = ?", (proxy_id,)).fetchone())
        if not proxy:
            raise HTTPException(status_code=404, detail="Proxy not found")
        timestamp = now()
        conn.execute("DELETE FROM proxy_rule WHERE id = ?", (proxy_id,))
        conn.execute(
            "UPDATE port_pool SET status = 'free', proxy_id = NULL, updated_at = ? WHERE port = ?",
            (timestamp, proxy["remote_port"]),
        )
        conn.execute(
            "UPDATE client_node SET config_version = config_version + 1, updated_at = ? WHERE id = ?",
            (timestamp, proxy["client_id"]),
        )
        client = get_client(conn, proxy["client_id"])
        log_operation(conn, "delete", "proxy", str(proxy_id), "success", "Proxy deleted")
        version = int(client["config_version"])

    await notify_agent(proxy["client_id"], version)
    return {"message": "Proxy deleted", "clientVersion": version}


@app.get("/api/ports")
def list_ports() -> dict[str, Any]:
    with db() as conn:
        ports = [row_to_dict(row) for row in conn.execute("SELECT * FROM port_pool ORDER BY port").fetchall()]
        return {"ports": ports}


@app.get("/api/agent/config")
def agent_config(clientId: str, currentVersion: int = 0) -> dict[str, Any]:
    with db() as conn:
        return build_agent_config(conn, clientId, currentVersion)


@app.post("/api/agent/report")
def agent_report(payload: AgentReport) -> dict[str, Any]:
    timestamp = now()
    normalized_status = "running" if payload.status == "success" else "failed"
    with db() as conn:
        get_client(conn, payload.clientId)
        if payload.status == "success":
            conn.execute(
                """
                UPDATE client_node
                SET applied_version = ?, last_report = ?, status = 'online', updated_at = ?
                WHERE id = ?
                """,
                (payload.version, payload.message, timestamp, payload.clientId),
            )
            conn.execute(
                "UPDATE proxy_rule SET status = ?, last_error = NULL, updated_at = ? WHERE client_id = ? AND enabled = 1",
                (normalized_status, timestamp, payload.clientId),
            )
        else:
            conn.execute(
                "UPDATE client_node SET last_report = ?, status = 'error', updated_at = ? WHERE id = ?",
                (payload.message, timestamp, payload.clientId),
            )
            conn.execute(
                "UPDATE proxy_rule SET status = 'failed', last_error = ?, updated_at = ? WHERE client_id = ? AND enabled = 1",
                (payload.message, timestamp, payload.clientId),
            )
        log_operation(conn, "report", "client", payload.clientId, payload.status, payload.message)
    return {"message": "Report accepted"}


@app.post("/api/agent/heartbeat")
def agent_heartbeat(payload: AgentHeartbeat) -> dict[str, Any]:
    with db() as conn:
        get_client(conn, payload.clientId)
        conn.execute(
            """
            UPDATE client_node
            SET status = 'online', last_heartbeat = ?, applied_version = MAX(applied_version, ?), last_report = ?, updated_at = ?
            WHERE id = ?
            """,
            (now(), payload.currentVersion, f"frpc: {payload.frpcStatus}", now(), payload.clientId),
        )
    return {"message": "Heartbeat accepted"}


@app.websocket("/ws/agent")
async def agent_socket(websocket: WebSocket) -> None:
    client_id = websocket.query_params.get("clientId", "")
    token = websocket.query_params.get("token", "")
    await websocket.accept()

    with db() as conn:
        client = row_to_dict(conn.execute("SELECT * FROM client_node WHERE id = ?", (client_id,)).fetchone())
        if not client or client["token"] != token:
            await websocket.send_json({"type": "ERROR", "message": "Invalid client id or token"})
            await websocket.close(code=1008)
            return
        conn.execute(
            "UPDATE client_node SET status = 'online', last_heartbeat = ?, updated_at = ? WHERE id = ?",
            (now(), now(), client_id),
        )

    agent_connections[client_id] = websocket
    await websocket.send_json({"type": "CONNECTED", "clientId": client_id})
    try:
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "HEARTBEAT":
                version = int(message.get("currentVersion", 0))
                with db() as conn:
                    conn.execute(
                        """
                        UPDATE client_node
                        SET status = 'online', last_heartbeat = ?, applied_version = MAX(applied_version, ?), updated_at = ?
                        WHERE id = ?
                        """,
                        (now(), version, now(), client_id),
                    )
                await websocket.send_json({"type": "HEARTBEAT_ACK", "ts": now()})
    except WebSocketDisconnect:
        pass
    finally:
        agent_connections.pop(client_id, None)
        with db() as conn:
            conn.execute("UPDATE client_node SET status = 'offline', updated_at = ? WHERE id = ?", (now(), client_id))


@app.get("/api/topology")
def topology() -> dict[str, Any]:
    with db() as conn:
        clients = [
            normalize_client_status(row_to_dict(row))
            for row in conn.execute("SELECT * FROM client_node ORDER BY id").fetchall()
        ]
        proxies = [
            row_to_dict(row)
            for row in conn.execute("SELECT * FROM proxy_rule ORDER BY client_id, id").fetchall()
        ]
        used_ports = conn.execute("SELECT COUNT(*) AS count FROM port_pool WHERE status = 'used'").fetchone()["count"]
        return {
            "server": {
                "id": "frps",
                "name": FRPS_NAME,
                "addr": FRPS_PUBLIC_ADDR,
                "bindPort": FRPS_BIND_PORT,
                "status": "online",
                "usedPorts": used_ports,
            },
            "clients": [
                {
                    "id": client["id"],
                    "name": client["name"],
                    "status": client["status"],
                    "configVersion": client["config_version"],
                    "appliedVersion": client["applied_version"],
                    "lastHeartbeat": client["last_heartbeat"],
                    "lastReport": client["last_report"],
                }
                for client in clients
            ],
            "proxies": [
                {
                    "id": proxy["id"],
                    "clientId": proxy["client_id"],
                    "name": proxy["name"],
                    "type": proxy["type"],
                    "local": f"{proxy['local_ip']}:{proxy['local_port']}",
                    "remote": f"{FRPS_PUBLIC_ADDR}:{proxy['remote_port']}",
                    "remotePort": proxy["remote_port"],
                    "status": proxy["status"],
                    "lastError": proxy["last_error"],
                }
                for proxy in proxies
            ],
        }


@app.get("/api/logs")
def logs() -> dict[str, Any]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM operation_log ORDER BY id DESC LIMIT 50").fetchall()
        return {"logs": [row_to_dict(row) for row in rows]}


@app.get("/api/status")
def status() -> dict[str, Any]:
    data = topology()
    return {
        "online": True,
        "serverInfo": {"version": "FrpCloud Mini"},
        "proxies": data["proxies"],
        "clients": data["clients"],
        "errors": [],
    }


if FRONTEND_DIST_PATH.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST_PATH / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(FRONTEND_DIST_PATH / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST_PATH / full_path
        if candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_PATH / "index.html")
