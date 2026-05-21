# FrpCloud Mini Development Plan

## Goal

Build a classroom-ready frp dynamic configuration manager that can demonstrate:

- one public `frps` server;
- multiple `frpc` clients;
- a Web management console;
- Python client agents for config delivery and status reporting;
- a visible `frps -> frpc -> proxy` topology graph in the Web UI.

## Classroom Topology

```text
                         Terminal 1: External user
                                  |
                                  | visit CloudServerIP:6000 / 6001
                                  v
                         Cloud server: frps
                             ^              ^
                             |              |
                             | frpc tunnel   | frpc tunnel
                             |              |
                Terminal 2: client-a    Terminal 3: client-b
                frpc + Agent + service  frpc + Agent + service
                    ^                         ^
                    |                         |
                    | WebSocket / HTTP        | WebSocket / HTTP
                    \___________   ___________/
                                \ /
                                 v
                         Terminal 4: Web manager
                         Vue + FastAPI + SQLite
```

## Planes

Control plane:

```text
Agent -> Web manager: WebSocket, config pull, heartbeat, report
```

Data plane:

```text
External user -> frps -> frpc -> local service
```

The Web manager does not forward user traffic. It only manages desired state, config versions, ports, and topology display.

## Single-Machine Development Topology

```text
Browser
  |
  v
Vue UI
  |
  v
FastAPI manager
  ^
  | WebSocket / HTTP
  v
Python Agent client-a
  |
  | write runtime/client-a/frpc.toml and reload frpc
  v
frpc client-a
  |
  | connect 127.0.0.1:7000
  v
frps
  |
  | expose 127.0.0.1:6000
  v
local demo service 127.0.0.1:8080
```

## Development Phases

### Phase 1: Minimum Dynamic Config Loop

1. Add SQLite-backed state for clients, proxies, port pool, and operation logs.
2. Add proxy creation/deletion APIs.
3. Add Agent config pull, heartbeat, report APIs.
4. Add Agent WebSocket notification.
5. Add a Python Agent that renders `frpc.toml`, calls frpc reload, and reports result.
6. Update the Web UI to create one TCP proxy and show result status.

Acceptance:

```text
Create client-a proxy in Web UI:
127.0.0.1:8080 -> 127.0.0.1:6000

Agent applies config and `http://127.0.0.1:6000` reaches the demo service.
```

### Phase 2: Multi-Client Simulation

1. Support `client-a` and `client-b` with separate Agent configs.
2. Support separate frpc admin ports, such as `7401` and `7402`.
3. Add automatic remote port allocation from `6000-6100`.
4. Show both clients and their proxies in the Web UI.

Acceptance:

```text
client-a: 127.0.0.1:8080 -> 127.0.0.1:6000
client-b: 127.0.0.1:8082 -> 127.0.0.1:6001
```

### Phase 3: Topology Visualization

1. Add `GET /api/topology`.
2. Add `TopologyGraph.vue`.
3. Display `external user -> frps -> frpc clients -> proxy rules`.
4. Use colors for online, offline, running, failed, and pending states.

Acceptance:

```text
The management Web UI clearly shows the frps-frpc connection topology and each proxy mapping.
```

### Phase 4: Classroom Deployment

1. Deploy `frps` to the cloud server.
2. Run the Web manager on terminal 4 with `0.0.0.0:8000`.
3. Run `frpc + Agent + demo service` on terminal 2 and terminal 3.
4. Use terminal 1 to visit `CloudServerIP:6000` and `CloudServerIP:6001`.

## API Sketch

Manager APIs:

```text
GET    /api/clients
POST   /api/clients
GET    /api/proxies
POST   /api/proxies
DELETE /api/proxies/{proxy_id}
GET    /api/ports
GET    /api/topology
```

Agent APIs:

```text
GET  /api/agent/config?clientId=client-a&currentVersion=1
POST /api/agent/report
POST /api/agent/heartbeat
WS   /ws/agent?clientId=client-a&token=xxx
```

WebSocket notification:

```json
{
  "type": "CONFIG_UPDATED",
  "clientId": "client-a",
  "version": 2
}
```

## Topology Endpoint Shape

```json
{
  "server": {
    "id": "frps",
    "name": "frps-server",
    "addr": "127.0.0.1",
    "bindPort": 7000,
    "status": "online"
  },
  "clients": [
    {
      "id": "client-a",
      "name": "client-a",
      "status": "online",
      "configVersion": 2,
      "appliedVersion": 2
    }
  ],
  "proxies": [
    {
      "id": 1,
      "clientId": "client-a",
      "name": "client-a-web",
      "type": "tcp",
      "local": "127.0.0.1:8080",
      "remote": "127.0.0.1:6000",
      "status": "running"
    }
  ]
}
```
