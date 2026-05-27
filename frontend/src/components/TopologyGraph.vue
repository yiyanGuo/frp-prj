<script setup>
import { computed } from "vue";

const props = defineProps({
  topology: {
    type: Object,
    default: () => ({ server: {}, clients: [], proxies: [] }),
  },
});

const proxiesByClient = computed(() => {
  const groups = {};
  for (const proxy of props.topology.proxies || []) {
    if (!groups[proxy.clientId]) {
      groups[proxy.clientId] = [];
    }
    groups[proxy.clientId].push(proxy);
  }
  return groups;
});

function statusClass(status) {
  if (["online", "running", "success"].includes(status)) {
    return "border-emerald-400/50 bg-emerald-400/10 text-emerald-200";
  }
  if (["pending", "reloading", "checking", "degraded"].includes(status)) {
    return "border-amber-400/50 bg-amber-400/10 text-amber-100";
  }
  if (["failed", "error", "down", "offline"].includes(status)) {
    return "border-rose-400/50 bg-rose-400/10 text-rose-200";
  }
  return "border-slate-600 bg-slate-800/70 text-slate-300";
}
</script>

<template>
  <section class="rounded-[28px] border border-slate-800/80 bg-slate-950/70 p-6 shadow-panel backdrop-blur">
    <div class="mb-6 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <p class="text-xs uppercase tracking-[0.22em] text-sky-300/80">Live Topology</p>
        <h2 class="mt-2 text-2xl font-semibold text-white">frps-frpc 连接拓扑</h2>
      </div>
      <div class="text-sm text-slate-400">
        数据流: 外网用户 -> frps -> frpc -> 本地服务
      </div>
    </div>

    <div class="overflow-x-auto pb-2">
      <div class="min-w-[920px]">
        <div class="flex justify-center">
          <div class="rounded-3xl border border-slate-700 bg-slate-900/80 px-6 py-4 text-center shadow-glow">
            <div class="text-sm font-semibold text-slate-100">外网用户</div>
            <div class="mt-1 text-xs text-slate-400">访问公网 remotePort</div>
          </div>
        </div>

        <div class="mx-auto h-10 w-px bg-gradient-to-b from-slate-500 to-sky-400"></div>

        <div class="flex justify-center">
          <div class="rounded-[28px] border border-sky-400/50 bg-sky-400/10 px-8 py-5 text-center shadow-glow">
            <div class="text-lg font-semibold text-sky-100">{{ topology.server?.name || "frps-server" }}</div>
            <div class="mt-1 font-mono text-xs text-sky-200/80">
              {{ topology.server?.addr || "-" }}:{{ topology.server?.bindPort || "-" }}
            </div>
            <div class="mt-3 inline-flex rounded-full border px-3 py-1 text-xs" :class="statusClass(topology.server?.status)">
              {{ topology.server?.status || "unknown" }} · used ports {{ topology.server?.usedPorts ?? 0 }}
            </div>
          </div>
        </div>

        <div class="mx-auto h-8 w-px bg-slate-600"></div>
        <div class="mx-auto h-px max-w-4xl bg-gradient-to-r from-transparent via-slate-600 to-transparent"></div>

        <div class="mt-8 grid gap-5" :class="(topology.clients?.length || 0) > 1 ? 'grid-cols-2' : 'grid-cols-1'">
          <article
            v-for="client in topology.clients"
            :key="client.id"
            class="rounded-[26px] border border-slate-800 bg-panel/90 p-5"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <div class="text-base font-semibold text-white">{{ client.name }}</div>
                <div class="mt-1 font-mono text-xs text-slate-500">{{ client.id }}</div>
              </div>
              <span class="rounded-full border px-3 py-1 text-xs" :class="statusClass(client.agentStatus)">
                Agent {{ client.agentStatus || client.status }}
              </span>
            </div>

            <div class="mt-4 grid grid-cols-3 gap-3 text-xs">
              <div class="rounded-2xl bg-slate-950/70 p-3">
                <div class="text-slate-500">Agent</div>
                <div class="mt-2 inline-flex rounded-full border px-2 py-1 text-[11px]" :class="statusClass(client.agentStatus)">
                  {{ client.agentStatus || "unknown" }}
                </div>
              </div>
              <div class="rounded-2xl bg-slate-950/70 p-3">
                <div class="text-slate-500">frpc</div>
                <div class="mt-2 inline-flex rounded-full border px-2 py-1 text-[11px]" :class="statusClass(client.frpcStatus)">
                  {{ client.frpcStatus || "unknown" }}
                </div>
              </div>
              <div class="rounded-2xl bg-slate-950/70 p-3">
                <div class="text-slate-500">Service</div>
                <div class="mt-2 inline-flex rounded-full border px-2 py-1 text-[11px]" :class="statusClass(client.serviceStatus)">
                  {{ client.serviceStatus || "unknown" }}
                </div>
              </div>
            </div>

            <div class="mt-3 grid grid-cols-2 gap-3 text-xs">
              <div class="rounded-2xl bg-slate-950/70 p-3">
                <div class="text-slate-500">配置版本</div>
                <div class="mt-1 text-slate-200">v{{ client.configVersion }}</div>
              </div>
              <div class="rounded-2xl bg-slate-950/70 p-3">
                <div class="text-slate-500">已应用</div>
                <div class="mt-1 text-slate-200">v{{ client.appliedVersion }}</div>
              </div>
            </div>

            <div v-if="client.healthMessage && client.healthMessage !== 'ok'" class="mt-3 rounded-2xl border border-amber-400/20 bg-amber-400/10 p-3 text-xs leading-5 text-amber-100">
              {{ client.healthMessage }}
            </div>

            <div class="mt-4 grid gap-2 text-xs">
              <div
                v-for="service in client.services || []"
                :key="service.id"
                class="flex items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-950/70 px-3 py-2"
              >
                <div>
                  <div class="font-semibold text-slate-200">{{ service.name }}</div>
                  <div class="font-mono text-[11px] text-slate-500">{{ service.localIP }}:{{ service.localPort }}</div>
                </div>
                <span class="rounded-full border px-2 py-1 text-[11px]" :class="statusClass(service.status)">
                  {{ service.status }}
                </span>
              </div>
            </div>

            <div class="mt-5 space-y-3">
              <div v-if="!proxiesByClient[client.id]?.length" class="rounded-2xl border border-dashed border-slate-700 p-4 text-center text-sm text-slate-500">
                暂无代理规则
              </div>
              <div
                v-for="proxy in proxiesByClient[client.id]"
                :key="proxy.id"
                class="rounded-2xl border border-slate-800 bg-slate-950/70 p-4"
              >
                <div class="flex items-center justify-between gap-3">
                  <div class="font-semibold text-slate-100">{{ proxy.name }}</div>
                  <span class="rounded-full border px-2 py-1 text-[11px]" :class="statusClass(proxy.status)">
                    {{ proxy.status }}
                  </span>
                </div>
                <div class="mt-3 grid gap-2 font-mono text-xs text-slate-400">
                  <div>公网入口: <span class="text-sky-200">{{ proxy.remote }}</span></div>
                  <div>本地服务: <span class="text-emerald-200">{{ proxy.local }}</span></div>
                  <div>
                    服务状态:
                    <span class="inline-flex rounded-full border px-2 py-0.5 text-[11px]" :class="statusClass(proxy.serviceStatus)">
                      {{ proxy.serviceName || "未匹配" }} · {{ proxy.serviceStatus || "unknown" }}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </article>
        </div>
      </div>
    </div>
  </section>
</template>
