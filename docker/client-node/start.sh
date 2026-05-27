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
  "services": [
    {
      "id": "service-1",
      "name": "Service 1",
      "localIP": "127.0.0.1",
      "localPort": 8081,
      "healthUrl": "http://127.0.0.1:8081"
    },
    {
      "id": "service-2",
      "name": "Service 2",
      "localIP": "127.0.0.1",
      "localPort": 8082,
      "healthUrl": "http://127.0.0.1:8082"
    }
  ],
  "localVersionPath": "/runtime/version.txt",
  "heartbeatInterval": 5,
  "reconnectDelay": 3
}
EOF

python /app/service.py --id service-1 --port 8081 --message "hello ${CLIENT_ID} 1" &
echo "$!" > /runtime/service-1.pid
python /app/service.py --id service-2 --port 8082 --message "hello ${CLIENT_ID} 2" &
echo "$!" > /runtime/service-2.pid
frpc -c /runtime/frpc.toml &
python /app/agent/agent.py /runtime/agent.json
