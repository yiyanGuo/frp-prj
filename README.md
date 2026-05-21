# FrpCloud Mini

FrpCloud Mini is a classroom-oriented frp dynamic configuration manager.

It demonstrates a practical control-plane/data-plane design:

- `frps` runs on a public server and forwards traffic;
- multiple `frpc` clients run on terminal machines;
- each client runs a Python Agent;
- the Web manager sends config update notifications through WebSocket;
- Agents pull config, render `frpc.toml`, reload local `frpc`, and report status;
- the Vue UI shows a live `frps -> frpc -> proxy` topology graph.

## Architecture

```text
External user -> public frps -> frpc client -> local service

Agent -> Web manager: config pull, heartbeat, status report
Web manager -> Agent: WebSocket update notification
```

## Project Layout

```text
backend/        FastAPI manager, SQLite state, Agent APIs, topology endpoint
frontend/       Vue management UI and topology graph
agent/          Python client Agent
frps/           sample frps config
frpc/           legacy sample frpc config
```

## Manager Development

Backend:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:

```bash
npm --prefix frontend install
npm --prefix frontend run dev
```

Open:

```text
http://127.0.0.1:5173
```

## Agent Development

```bash
pip install -r agent/requirements.txt
python agent/agent.py agent/agent-client-a.example.json
python agent/agent.py agent/agent-client-b.example.json
```

## Important Environment Variables

```text
APP_DB_PATH=backend/config/app.db
FRPS_NAME=frps-server
FRPS_PUBLIC_ADDR=127.0.0.1
FRPS_BIND_PORT=7000
FRP_AUTH_TOKEN=test-token
PORT_POOL_START=6000
PORT_POOL_END=6100
CLIENT_OFFLINE_SECONDS=30
```

For classroom deployment, set `FRPS_PUBLIC_ADDR` to the cloud server public IP before starting the manager.

## Main APIs

```text
GET    /api/clients
POST   /api/clients
GET    /api/proxies
POST   /api/proxies
DELETE /api/proxies/{proxy_id}
GET    /api/topology
GET    /api/logs

GET    /api/agent/config
POST   /api/agent/report
POST   /api/agent/heartbeat
WS     /ws/agent
```

## Demo Guides

- `docs/development-plan.md`
- `docs/single-machine-demo.md`
- `docs/docker-demo.md`
- `docs/classroom-demo.md`
