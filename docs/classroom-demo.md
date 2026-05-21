# Classroom Demo

## Device Roles

| Device | Role | Runs |
|---|---|---|
| Cloud server | Public frp server | `frps` |
| Terminal 1 | External user | Browser |
| Terminal 2 | client-a | `frpc + Agent + local service` |
| Terminal 3 | client-b | `frpc + Agent + local service` |
| Terminal 4 | Web manager | `Vue + FastAPI + SQLite` |

## Network

Terminals 2, 3, and 4 can join the same phone hotspot. Agents on terminals 2 and 3 should actively connect to terminal 4.

```text
Agent -> Web manager: WebSocket + HTTP
frpc  -> Cloud frps: frp tunnel
External user -> Cloud frps remote port: data traffic
```

## Cloud Security Group

Open at least:

```text
7000       frps bind port
6000-6100  remote port pool
7500       frps dashboard, optional
```

## Manager Environment

Set the public frps address before starting the manager:

```bash
export FRPS_PUBLIC_ADDR=<cloud-server-public-ip>
export FRPS_BIND_PORT=7000
export FRP_AUTH_TOKEN=test-token
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Agents should connect to the manager's hotspot IP:

```text
ws://<manager-lan-ip>:8000/ws/agent
http://<manager-lan-ip>:8000
```

## Demo Script

1. Open the Web manager on terminal 4.
2. Show the topology graph with `client-a` and `client-b`.
3. Start local services on terminal 2 and terminal 3.
4. Create a proxy for `client-a`, such as `127.0.0.1:8080 -> cloud:6000`.
5. Use terminal 1 to visit `http://<cloud-server-public-ip>:6000`.
6. Create a proxy for `client-b`, such as `127.0.0.1:8080 -> cloud:6001`.
7. Show both links in the topology graph.
8. Delete a proxy and show that the port is released.
