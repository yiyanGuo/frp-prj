# Docker Device Demo

This demo uses one Docker container to simulate one device.

## Nodes

| Container | Simulated device | Processes |
|---|---|---|
| `manager` | Web manager | FastAPI + built Vue UI |
| `frps` | public cloud server | frps |
| `client-a-node` | client terminal A | local service + frpc + Agent |
| `client-b-node` | client terminal B | local service + frpc + Agent |
| `user-node` | external user | curl client |

## Client Services

Both client services bind only to container-local `127.0.0.1:8080`.

```text
client-a-node: hello client-a
client-b-node: hello client-b
```

Because the services bind to `127.0.0.1` inside their own containers, `user-node` cannot directly access them before frp proxy rules are configured.

## Start

```bash
docker compose up --build -d
```

Open the manager UI:

```text
http://127.0.0.1:8000
```

The Agents are already running inside `client-a-node` and `client-b-node`; you do not need to start host-side Agents for this Docker demo.

## Verify Direct Access Fails Before frp

```bash
docker compose exec user-node curl -sS --max-time 3 http://client-a-node:8080
docker compose exec user-node curl -sS --max-time 3 http://client-b-node:8080
```

Both should fail, because the local services are bound to `127.0.0.1` inside their own containers.

## Configure Proxies

Create these proxies in the Web UI or through API:

```text
client-a:
  localIP = 127.0.0.1
  localPort = 8080
  remotePort = 6000

client-b:
  localIP = 127.0.0.1
  localPort = 8080
  remotePort = 6001
```

## Verify Access Through frps

From `user-node`:

```bash
docker compose exec user-node curl -sS http://frps:6000
docker compose exec user-node curl -sS http://frps:6001
```

Expected output:

```text
hello client-a
hello client-b
```

The same result is also visible in the manager topology graph: both clients should be online, applied version should match config version, and both proxies should be `running`.
