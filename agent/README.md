# Client Agent

The agent runs on each frpc client machine. It connects to the Web manager, pulls the desired config, writes `frpc.toml`, reloads local frpc, and reports the result.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r agent/requirements.txt
```

## Run

```bash
python agent/agent.py agent/agent-client-a.example.json
python agent/agent.py agent/agent-client-b.example.json
```

Keep `frpc` running with the same config path and an enabled local admin API.
