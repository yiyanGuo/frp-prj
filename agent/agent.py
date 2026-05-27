from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests
import websocket


class Agent:
    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        self.client_id = self.config["clientId"]
        self.token = self.config["token"]
        self.local_version = self.read_local_version()
        self.session = requests.Session()
        self.ws: websocket.WebSocketApp | None = None
        self.sync_lock = threading.Lock()

    def read_local_version(self) -> int:
        version_path = Path(self.config["localVersionPath"])
        if not version_path.exists():
            return 0
        try:
            return int(version_path.read_text(encoding="utf-8").strip() or "0")
        except ValueError:
            return 0

    def write_local_version(self, version: int) -> None:
        version_path = Path(self.config["localVersionPath"])
        version_path.parent.mkdir(parents=True, exist_ok=True)
        version_path.write_text(str(version), encoding="utf-8")
        self.local_version = version

    def manager_url(self, path: str) -> str:
        return f"{self.config['managerUrl'].rstrip('/')}{path}"

    def render_toml(self, payload: dict[str, Any]) -> str:
        server = payload["server"]
        web_server = payload["frpcWebServer"]
        lines = [
            f'serverAddr = "{server["addr"]}"',
            f'serverPort = {server["port"]}',
            "",
            'auth.method = "token"',
            f'auth.token = "{server["token"]}"',
            "",
            f'webServer.addr = "{web_server["addr"]}"',
            f'webServer.port = {web_server["port"]}',
            f'webServer.user = "{web_server["user"]}"',
            f'webServer.password = "{web_server["password"]}"',
        ]
        for proxy in payload["proxies"]:
            lines.extend(
                [
                    "",
                    "[[proxies]]",
                    f'name = "{proxy["name"]}"',
                    f'type = "{proxy["type"]}"',
                    f'localIP = "{proxy["localIP"]}"',
                    f'localPort = {proxy["localPort"]}',
                    f'remotePort = {proxy["remotePort"]}',
                ]
            )
        return "\n".join(lines) + "\n"

    def fetch_config(self) -> dict[str, Any]:
        response = self.session.get(
            self.manager_url("/api/agent/config"),
            params={"clientId": self.client_id, "currentVersion": self.local_version},
            timeout=10,
        )
        response.raise_for_status()
        return response.json()

    def write_frpc_config(self, content: str) -> Path | None:
        path = Path(self.config["frpcConfigPath"])
        path.parent.mkdir(parents=True, exist_ok=True)
        backup_path = None
        if path.exists():
            backup_path = path.with_suffix(path.suffix + ".bak")
            shutil.copyfile(path, backup_path)
        path.write_text(content, encoding="utf-8")
        return backup_path

    def reload_frpc(self) -> None:
        response = self.session.get(
            f"{self.config['frpcAdminUrl'].rstrip('/')}/api/reload",
            auth=(self.config["frpcAdminUser"], self.config["frpcAdminPassword"]),
            timeout=10,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"frpc reload failed: {response.status_code} {response.text}")

    def report(self, version: int, status: str, message: str) -> None:
        response = self.session.post(
            self.manager_url("/api/agent/report"),
            json={"clientId": self.client_id, "version": version, "status": status, "message": message},
            timeout=10,
        )
        response.raise_for_status()

    def heartbeat_http(self) -> None:
        health = self.collect_health()
        response = self.session.post(
            self.manager_url("/api/agent/heartbeat"),
            json={
                "clientId": self.client_id,
                "currentVersion": self.local_version,
                "frpcStatus": health["frpcStatus"],
                "serviceStatus": health["serviceStatus"],
                "services": health["services"],
                "message": health["message"],
            },
            timeout=10,
        )
        response.raise_for_status()

    def service_definitions(self) -> list[dict[str, Any]]:
        services = self.config.get("services")
        if isinstance(services, list) and services:
            return services
        service_url = self.config.get("serviceHealthUrl", "http://127.0.0.1:8080")
        return [
            {
                "id": "service",
                "name": "Service",
                "localIP": "127.0.0.1",
                "localPort": 8080,
                "healthUrl": service_url,
            }
        ]

    def collect_service_health(self) -> tuple[str, list[dict[str, Any]], list[str]]:
        service_results = []
        messages = []
        for index, service in enumerate(self.service_definitions(), start=1):
            service_id = str(service.get("id") or f"service-{index}")
            service_name = str(service.get("name") or service_id)
            health_url = str(service.get("healthUrl") or self.config.get("serviceHealthUrl", "http://127.0.0.1:8080"))
            result = {
                "id": service_id,
                "name": service_name,
                "localIP": str(service.get("localIP") or "127.0.0.1"),
                "localPort": int(service.get("localPort") or 0),
                "healthUrl": health_url,
                "status": "running",
                "message": "ok",
            }
            try:
                response = self.session.get(health_url, timeout=3)
                if response.status_code >= 400:
                    result["status"] = "error"
                    result["message"] = f"status {response.status_code}"
            except Exception as exc:
                result["status"] = "down"
                result["message"] = f"unreachable: {exc}"

            if result["message"] != "ok":
                messages.append(f"{service_id} {result['message']}")
            service_results.append(result)

        running_count = sum(1 for service in service_results if service["status"] == "running")
        if running_count == len(service_results):
            service_status = "running"
        elif running_count > 0:
            service_status = "degraded"
        else:
            service_status = "down"
        return service_status, service_results, messages

    def collect_health(self) -> dict[str, Any]:
        frpc_status = "running"
        messages = []

        try:
            response = self.session.get(
                f"{self.config['frpcAdminUrl'].rstrip('/')}/api/status",
                auth=(self.config["frpcAdminUser"], self.config["frpcAdminPassword"]),
                timeout=3,
            )
            if response.status_code >= 400:
                frpc_status = "error"
                messages.append(f"frpc admin status {response.status_code}")
        except Exception as exc:
            frpc_status = "down"
            messages.append(f"frpc admin unreachable: {exc}")

        service_status, service_results, service_messages = self.collect_service_health()
        messages.extend(service_messages)

        return {
            "frpcStatus": frpc_status,
            "serviceStatus": service_status,
            "services": service_results,
            "message": "; ".join(messages) if messages else "ok",
        }

    def send_health_report(self) -> None:
        if not self.ws:
            return
        health = self.collect_health()
        self.ws.send(
            json.dumps(
                {
                    "type": "HEALTH_REPORT",
                    "clientId": self.client_id,
                    "currentVersion": self.local_version,
                    **health,
                }
            )
        )

    def sync_once(self, force: bool = False) -> None:
        with self.sync_lock:
            payload = self.fetch_config()
            if not force and not payload.get("hasUpdate"):
                return

            version = int(payload["version"])
            backup_path = None
            try:
                toml_content = self.render_toml(payload)
                backup_path = self.write_frpc_config(toml_content)
                self.reload_frpc()
                self.write_local_version(version)
                self.report(version, "success", "frpc reload success")
                print(f"[{self.client_id}] applied version {version}")
            except Exception as exc:
                target = Path(self.config["frpcConfigPath"])
                if backup_path and backup_path.exists():
                    shutil.copyfile(backup_path, target)
                self.report(version, "failed", str(exc))
                print(f"[{self.client_id}] failed to apply version {version}: {exc}")

    def on_open(self, ws: websocket.WebSocketApp) -> None:
        print(f"[{self.client_id}] websocket connected")
        threading.Thread(target=lambda: self.sync_once(force=True), daemon=True).start()

    def on_message(self, ws: websocket.WebSocketApp, raw: str) -> None:
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            return
        if message.get("type") == "CONFIG_UPDATED":
            threading.Thread(target=self.sync_once, daemon=True).start()
        elif message.get("type") == "HEALTH_CHECK":
            threading.Thread(target=self.send_health_report, daemon=True).start()
        elif message.get("type") == "ERROR":
            print(f"[{self.client_id}] websocket error: {message.get('message')}")

    def on_close(self, ws: websocket.WebSocketApp, status_code: int, message: str) -> None:
        print(f"[{self.client_id}] websocket closed: {status_code} {message}")

    def on_error(self, ws: websocket.WebSocketApp, error: Exception) -> None:
        print(f"[{self.client_id}] websocket error: {error}")

    def heartbeat_loop(self) -> None:
        interval = int(self.config.get("heartbeatInterval", 10))
        while True:
            try:
                if self.ws:
                    self.ws.send(json.dumps({"type": "HEARTBEAT", "currentVersion": self.local_version}))
                self.heartbeat_http()
            except Exception as exc:
                print(f"[{self.client_id}] heartbeat failed: {exc}")
            time.sleep(interval)

    def run(self) -> None:
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
        delay = int(self.config.get("reconnectDelay", 3))
        while True:
            query = urlencode({"clientId": self.client_id, "token": self.token})
            ws_url = f"{self.config['managerWsUrl']}?{query}"
            self.ws = websocket.WebSocketApp(
                ws_url,
                on_open=self.on_open,
                on_message=self.on_message,
                on_close=self.on_close,
                on_error=self.on_error,
            )
            self.ws.run_forever(ping_interval=20, ping_timeout=10)
            time.sleep(delay)


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python agent/agent.py <agent-config.json>")
        raise SystemExit(2)
    Agent(Path(sys.argv[1])).run()


if __name__ == "__main__":
    main()
