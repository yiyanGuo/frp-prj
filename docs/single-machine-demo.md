# Single-Machine Demo

This mode validates the full control loop on one machine before moving to four terminals and one cloud server.

## Ports

| Component | Address |
|---|---|
| Web manager API | `127.0.0.1:8000` |
| Vue dev server | `127.0.0.1:5173` |
| frps bind port | `127.0.0.1:7000` |
| client-a frpc admin | `127.0.0.1:7401` |
| client-b frpc admin | `127.0.0.1:7402` |
| demo service A | `127.0.0.1:8080` |
| demo service B | `127.0.0.1:8082` |
| remote port A | `127.0.0.1:6000` |
| remote port B | `127.0.0.1:6001` |

## Steps

1. Start `frps` on `127.0.0.1:7000`.
2. Start the FastAPI manager.
3. Start the Vue frontend.
4. Start `frpc` for each client with `runtime/client-a/frpc.toml` and `runtime/client-b/frpc.toml`.
5. Start one Python Agent per client.
6. Start demo services on `8080` and `8082`.
7. Create TCP proxies in the Web UI.
8. Visit `http://127.0.0.1:6000` and `http://127.0.0.1:6001`.

The Web UI topology graph should show:

```text
external user -> frps -> client-a/client-b -> proxy mappings
```

## Agent Commands

```bash
python agent/agent.py agent/agent-client-a.example.json
python agent/agent.py agent/agent-client-b.example.json
```

## FastAPI Command

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

## Vue Command

```bash
npm --prefix frontend install
npm --prefix frontend run dev
```
