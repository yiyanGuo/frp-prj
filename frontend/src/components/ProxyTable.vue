<script setup>
defineProps({
  proxies: {
    type: Array,
    default: () => [],
  },
});
</script>

<template>
  <div class="overflow-hidden rounded-2xl border border-slate-800 bg-panel shadow-panel">
    <div class="border-b border-slate-800 px-4 py-3 text-sm font-semibold text-slate-200">
      当前代理
    </div>
    <div class="overflow-x-auto">
      <table class="min-w-full divide-y divide-slate-800 text-left text-sm">
        <thead class="bg-slate-900/70 text-slate-400">
          <tr>
            <th class="px-4 py-3 font-medium">名称</th>
            <th class="px-4 py-3 font-medium">类型</th>
            <th class="px-4 py-3 font-medium">状态</th>
            <th class="px-4 py-3 font-medium">远端端口</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-800/80">
          <tr v-if="!proxies.length">
            <td colspan="4" class="px-4 py-6 text-center text-slate-400">
              暂无代理数据，确认 frps Dashboard 已开启并可访问。
            </td>
          </tr>
          <tr v-for="proxy in proxies" :key="`${proxy.type}-${proxy.name}`" class="bg-slate-950/40">
            <td class="px-4 py-3 text-slate-100">{{ proxy.name || "-" }}</td>
            <td class="px-4 py-3 text-slate-300">{{ proxy.type || "-" }}</td>
            <td class="px-4 py-3">
              <span
                class="rounded-full px-2 py-1 text-xs"
                :class="
                  proxy.status === 'online'
                    ? 'bg-emerald-400/10 text-emerald-300'
                    : 'bg-amber-400/10 text-amber-300'
                "
              >
                {{ proxy.status || "unknown" }}
              </span>
            </td>
            <td class="px-4 py-3 text-slate-300">
              {{ proxy.conf?.remotePort ?? proxy.conf?.vhostHTTPPort ?? proxy.conf?.vhostHTTPSPort ?? "-" }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

