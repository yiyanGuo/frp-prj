<script setup>
defineProps({
  online: {
    type: Boolean,
    default: false,
  },
});
</script>

<template>
  <span
    class="inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em]"
    :class="
      online
        ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300'
        : 'border-rose-400/30 bg-rose-400/10 text-rose-300'
    "
  >
    <span
      class="h-2 w-2 rounded-full"
      :class="online ? 'bg-emerald-300 shadow-[0_0_12px_rgba(110,231,183,0.8)]' : 'bg-rose-300'"
    />
    {{ online ? "Dashboard Online" : "Dashboard Offline" }}
  </span>
</template>

