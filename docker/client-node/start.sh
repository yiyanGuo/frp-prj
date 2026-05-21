#!/bin/sh
set -eu

mkdir -p /runtime

cat > /runtime/frpc.toml <<EOF
serverAddr = "frps"
serverPort = 7000

auth.method = "token"
auth.token = "test-token"

webServer.addr = "127.0.0.1"
webServer.port = 7400
webServer.user = "admin"
webServer.password = "admin"
EOF

cat > /runtime/agent.json <<EOF
{
  "clientId": "${CLIENT_ID}",
  "token": "${AGENT_TOKEN}",
  "managerUrl": "http://manager:8000",
  "managerWsUrl": "ws://manager:8000/ws/agent",
  "frpcConfigPath": "/runtime/frpc.toml",
  "frpcAdminUrl": "http://127.0.0.1:7400",
  "frpcAdminUser": "admin",
  "frpcAdminPassword": "admin",
  "localVersionPath": "/runtime/version.txt",
  "heartbeatInterval": 5,
  "reconnectDelay": 3
}
EOF

python /app/service.py &
frpc -c /runtime/frpc.toml &
python /app/agent/agent.py /runtime/agent.json
