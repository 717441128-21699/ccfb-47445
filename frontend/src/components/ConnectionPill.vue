<script setup lang="ts">
import { computed } from 'vue'
import type { ConnectionState } from '../useBanquetFeed'

const props = defineProps<{ state: ConnectionState; warm?: boolean }>()
const label = computed(() =>
  props.state === 'live'
    ? '已连线'
    : props.state === 'connecting'
      ? '连线中'
      : props.state === 'offline'
        ? '断线重连中'
        : '未选场',
)
</script>

<template>
  <span class="conn">
    <span class="dot" :class="state"></span>{{ label }}
  </span>
</template>
