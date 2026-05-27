<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import TopologyGraph from "./components/TopologyGraph.vue";

const loading = ref(false);
const errorMessage = ref("");
const successMessage = ref("");
const topology = ref({ server: {}, clients: [], proxies: [] });
const logs = ref([]);
const form = ref({
  clientId: "client-a",
  name: "client-a-service-1",
  type: "tcp",
  localIP: "127.0.0.1",
  localPort: 8081,
  remotePort: "",
});
let refreshTimer = null;

const onlineClients = computed(() => topology.value.clients.filter((client) => client.agentStatus === "online"));
const runningProxies = computed(() => topology.value.proxies.filter((proxy) => proxy.status === "running"));
const usedPorts = computed(() => topology.value.server?.usedPorts ?? 0);

async function requestJson(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || payload.message || "Request failed");
  }
  return payload;
}

async function refresh() {
  try {
    const [topologyPayload, logsPayload] = await Promise.all([
      requestJson("/api/topology"),
      requestJson("/api/logs"),
    ]);
    topology.value = topologyPayload;
    logs.value = logsPayload.logs || [];
    if (!form.value.clientId && topology.value.clients.length) {
      form.value.clientId = topology.value.clients[0].id;
    }
  } catch (error) {
    errorMessage.value = error.message;
  }
}

async function createProxy() {
  loading.value = true;
  errorMessage.value = "";
  successMessage.value = "";
  try {
    const payload = {
      clientId: form.value.clientId,
      name: form.value.name,
      type: "tcp",
      localIP: form.value.localIP,
      localPort: Number(form.value.localPort),
      remotePort: form.value.remotePort ? Number(form.value.remotePort) : null,
    };
    const result = await requestJson("/api/proxies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    successMessage.value = `代理已创建，公网端口 ${result.remotePort}，已通知 Agent 应用配置。`;
    form.value.remotePort = "";
    await refresh();
  } catch (error) {
    errorMessage.value = error.message;
  } finally {
    loading.value = false;
  }
}

async function deleteProxy(proxy) {
  loading.value = true;
  errorMessage.value = "";
  successMessage.value = "";
  try {
    await requestJson(`/api/proxies/${proxy.id}`, { method: "DELETE" });
    successMessage.value = `已删除 ${proxy.name}，端口 ${proxy.remotePort} 已释放。`;
    await refresh();
  } catch (error) {
    errorMessage.value = error.message;
  } finally {
    loading.value = false;
  }
}

function formatTime(ts) {
  if (!ts) {
    return "-";
  }
  return new Date(ts * 1000).toLocaleTimeString();
}

function statusClass(status) {
  if (["online", "running", "success"].includes(status)) {
    return "bg-emerald-400/10 text-emerald-300 border-emerald-400/30";
  }
  if (["pending", "reloading", "checking", "degraded"].includes(status)) {
    return "bg-amber-400/10 text-amber-200 border-amber-400/30";
  }
  if (["failed", "error", "down", "offline"].includes(status)) {
    return "bg-rose-400/10 text-rose-300 border-rose-400/30";
  }
  return "bg-slate-800 text-slate-300 border-slate-700";
}

onMounted(async () => {
  await refresh();
  refreshTimer = window.setInterval(refresh, 3000);
});

onUnmounted(() => {
  if (refreshTimer) {
    window.clearInterval(refreshTimer);
  }
});
</script>

<template>
  <main class="min-h-screen px-4 py-8 text-slate-100 sm:px-6 lg:px-10">
    <div class="mx-auto flex max-w-7xl flex-col gap-6">
      <section class="rounded-[32px] border border-slate-800/80 bg-slate-950/75 p-6 shadow-panel backdrop-blur">
        <div class="flex flex-col gap-6 xl:flex-row xl:items-end xl:justify-between">
          <div>
            <p class="text-sm uppercase tracking-[0.28em] text-sky-300/80">FrpCloud Mini</p>
            <h1 class="mt-3 text-4xl font-semibold tracking-tight text-white sm:text-5xl">
              多客户端 frp 动态配置管理台
            </h1>
            <p class="mt-4 max-w-3xl text-sm leading-6 text-slate-400 sm:text-base">
              通过 WebSocket Agent 管理多台 frpc：Web 管理端负责端口分配和配置版本，Agent 负责本地写入 frpc.toml、reload 并回传状态。
            </p>
          </div>
          <button
            type="button"
            class="rounded-full border border-sky-400/30 bg-sky-400/10 px-5 py-2 text-sm font-semibold text-sky-200 transition hover:border-sky-300 hover:bg-sky-400/20"
            @click="refresh"
          >
            刷新状态
          </button>
        </div>

        <div class="mt-8 grid gap-4 md:grid-cols-4">
          <div class="rounded-3xl border border-slate-800 bg-panel p-5">
            <div class="text-xs uppercase tracking-[0.18em] text-slate-500">frps</div>
            <div class="mt-3 font-mono text-sm text-sky-200">
              {{ topology.server?.addr }}:{{ topology.server?.bindPort }}
            </div>
          </div>
          <div class="rounded-3xl border border-slate-800 bg-panel p-5">
            <div class="text-xs uppercase tracking-[0.18em] text-slate-500">在线 Client</div>
            <div class="mt-3 text-3xl font-semibold text-white">{{ onlineClients.length }}/{{ topology.clients.length }}</div>
          </div>
          <div class="rounded-3xl border border-slate-800 bg-panel p-5">
            <div class="text-xs uppercase tracking-[0.18em] text-slate-500">运行代理</div>
            <div class="mt-3 text-3xl font-semibold text-white">{{ runningProxies.length }}/{{ topology.proxies.length }}</div>
          </div>
          <div class="rounded-3xl border border-slate-800 bg-panel p-5">
            <div class="text-xs uppercase tracking-[0.18em] text-slate-500">已用端口</div>
            <div class="mt-3 text-3xl font-semibold text-white">{{ usedPorts }}</div>
          </div>
        </div>

        <div v-if="successMessage" class="mt-5 rounded-2xl border border-emerald-400/20 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-200">
          {{ successMessage }}
        </div>
        <div v-if="errorMessage" class="mt-5 rounded-2xl border border-rose-400/20 bg-rose-400/10 px-4 py-3 text-sm text-rose-200">
          {{ errorMessage }}
        </div>
      </section>

      <TopologyGraph :topology="topology" />

      <section class="grid gap-6 xl:grid-cols-[420px_minmax(0,1fr)]">
        <form class="rounded-[28px] border border-slate-800 bg-slate-950/70 p-6 shadow-panel" @submit.prevent="createProxy">
          <p class="text-xs uppercase tracking-[0.22em] text-amber-300/80">Proxy Orchestration</p>
          <h2 class="mt-2 text-2xl font-semibold text-white">创建 TCP 代理</h2>
          <p class="mt-2 text-sm leading-6 text-slate-400">
            公网端口留空时由端口池自动分配。创建成功后，后端会推送 WebSocket 通知给对应 Agent。
          </p>

          <div class="mt-6 space-y-4">
            <label class="block">
              <span class="text-sm text-slate-300">Client</span>
              <select v-model="form.clientId" class="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-400">
                <option v-for="client in topology.clients" :key="client.id" :value="client.id">
                  {{ client.name }} · Agent {{ client.agentStatus || client.status }}
                </option>
              </select>
            </label>

            <label class="block">
              <span class="text-sm text-slate-300">代理名称</span>
              <input v-model="form.name" class="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-400" />
            </label>

            <div class="grid grid-cols-2 gap-4">
              <label class="block">
                <span class="text-sm text-slate-300">本地 IP</span>
                <input v-model="form.localIP" class="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-400" />
              </label>
              <label class="block">
                <span class="text-sm text-slate-300">本地端口</span>
                <input v-model="form.localPort" type="number" class="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-400" />
              </label>
            </div>

            <label class="block">
              <span class="text-sm text-slate-300">公网端口，可留空</span>
              <input v-model="form.remotePort" type="number" placeholder="自动分配" class="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none placeholder:text-slate-600 focus:border-sky-400" />
            </label>
          </div>

          <button
            type="submit"
            :disabled="loading"
            class="mt-6 w-full rounded-full bg-amber-400 px-5 py-3 text-sm font-semibold text-slate-950 transition hover:bg-amber-300 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400"
          >
            {{ loading ? "处理中..." : "创建并下发配置" }}
          </button>
        </form>

        <section class="space-y-6">
          <div class="rounded-[28px] border border-slate-800 bg-slate-950/70 p-6 shadow-panel">
            <h2 class="text-xl font-semibold text-white">Client 节点</h2>
            <div class="mt-4 overflow-x-auto">
              <table class="min-w-full divide-y divide-slate-800 text-left text-sm">
                <thead class="text-xs uppercase tracking-[0.18em] text-slate-500">
                  <tr>
                    <th class="px-3 py-3 font-medium">名称</th>
                    <th class="px-3 py-3 font-medium">Agent</th>
                    <th class="px-3 py-3 font-medium">frpc</th>
                    <th class="px-3 py-3 font-medium">服务</th>
                    <th class="px-3 py-3 font-medium">服务明细</th>
                    <th class="px-3 py-3 font-medium">Health</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-800/80">
                  <tr v-for="client in topology.clients" :key="client.id">
                    <td class="px-3 py-3">
                      <div class="font-semibold text-slate-100">{{ client.name }}</div>
                      <div class="font-mono text-xs text-slate-500">{{ client.id }}</div>
                    </td>
                    <td class="px-3 py-3">
                      <span class="rounded-full border px-2 py-1 text-xs" :class="statusClass(client.agentStatus)">{{ client.agentStatus }}</span>
                    </td>
                    <td class="px-3 py-3">
                      <span class="rounded-full border px-2 py-1 text-xs" :class="statusClass(client.frpcStatus)">{{ client.frpcStatus }}</span>
                    </td>
                    <td class="px-3 py-3">
                      <span class="rounded-full border px-2 py-1 text-xs" :class="statusClass(client.serviceStatus)">{{ client.serviceStatus }}</span>
                    </td>
                    <td class="px-3 py-3">
                      <div class="flex flex-col gap-2">
                        <div
                          v-for="service in client.services || []"
                          :key="service.id"
                          class="flex items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-950/60 px-3 py-2"
                        >
                          <div>
                            <div class="text-xs font-semibold text-slate-200">{{ service.name }}</div>
                            <div class="font-mono text-[11px] text-slate-500">{{ service.localIP }}:{{ service.localPort }}</div>
                          </div>
                          <span class="rounded-full border px-2 py-1 text-[11px]" :class="statusClass(service.status)">
                            {{ service.status }}
                          </span>
                        </div>
                        <div v-if="!(client.services || []).length" class="text-xs text-slate-500">暂无明细</div>
                      </div>
                    </td>
                    <td class="px-3 py-3 text-slate-400">
                      <div>{{ formatTime(client.lastHealthReport || client.lastHeartbeat) }}</div>
                      <div class="mt-1 text-xs text-slate-500">v{{ client.configVersion }} / v{{ client.appliedVersion }}</div>
                      <div v-if="client.healthMessage && client.healthMessage !== 'ok'" class="mt-1 max-w-[220px] truncate text-xs text-amber-200">
                        {{ client.healthMessage }}
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="rounded-[28px] border border-slate-800 bg-slate-950/70 p-6 shadow-panel">
            <h2 class="text-xl font-semibold text-white">代理规则</h2>
            <div class="mt-4 overflow-x-auto">
              <table class="min-w-full divide-y divide-slate-800 text-left text-sm">
                <thead class="text-xs uppercase tracking-[0.18em] text-slate-500">
                  <tr>
                    <th class="px-3 py-3 font-medium">代理</th>
                    <th class="px-3 py-3 font-medium">Client</th>
                    <th class="px-3 py-3 font-medium">映射</th>
                    <th class="px-3 py-3 font-medium">状态</th>
                    <th class="px-3 py-3 font-medium">服务</th>
                    <th class="px-3 py-3 font-medium">操作</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-800/80">
                  <tr v-if="!topology.proxies.length">
                    <td colspan="6" class="px-3 py-8 text-center text-slate-500">暂无代理，创建一条 TCP 代理开始演示。</td>
                  </tr>
                  <tr v-for="proxy in topology.proxies" :key="proxy.id">
                    <td class="px-3 py-3 font-semibold text-slate-100">{{ proxy.name }}</td>
                    <td class="px-3 py-3 text-slate-300">{{ proxy.clientId }}</td>
                    <td class="px-3 py-3 font-mono text-xs text-slate-400">
                      <div class="text-sky-200">{{ proxy.remote }}</div>
                      <div class="mt-1">-> {{ proxy.local }}</div>
                    </td>
                    <td class="px-3 py-3">
                      <span class="rounded-full border px-2 py-1 text-xs" :class="statusClass(proxy.status)">{{ proxy.status }}</span>
                    </td>
                    <td class="px-3 py-3">
                      <div class="text-xs text-slate-400">{{ proxy.serviceName || "未匹配" }}</div>
                      <span class="mt-1 inline-flex rounded-full border px-2 py-1 text-xs" :class="statusClass(proxy.serviceStatus)">
                        {{ proxy.serviceStatus || "unknown" }}
                      </span>
                    </td>
                    <td class="px-3 py-3">
                      <button class="rounded-full border border-rose-400/30 px-3 py-1 text-xs text-rose-200 hover:bg-rose-400/10" @click="deleteProxy(proxy)">
                        删除
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>
      </section>

      <section class="rounded-[28px] border border-slate-800 bg-slate-950/70 p-6 shadow-panel">
        <h2 class="text-xl font-semibold text-white">操作日志</h2>
        <div class="mt-4 grid gap-3">
          <div v-if="!logs.length" class="text-sm text-slate-500">暂无日志。</div>
          <div v-for="log in logs.slice(0, 8)" :key="log.id" class="rounded-2xl border border-slate-800 bg-panel/80 px-4 py-3 text-sm">
            <div class="flex flex-wrap items-center gap-3">
              <span class="font-semibold text-slate-100">{{ log.action }}</span>
              <span class="text-slate-500">{{ log.target_type }}:{{ log.target_id }}</span>
              <span class="rounded-full border px-2 py-1 text-xs" :class="statusClass(log.result)">{{ log.result }}</span>
              <span class="ml-auto text-xs text-slate-500">{{ formatTime(log.created_at) }}</span>
            </div>
            <div class="mt-2 text-slate-400">{{ log.message }}</div>
          </div>
        </div>
      </section>
    </div>
  </main>
</template>
