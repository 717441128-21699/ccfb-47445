<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import type { BanquetSummary } from '../types'

const props = defineProps<{ banquets: BanquetSummary[]; activeDate?: string }>()

const statusLabel: Record<string, string> = {
  placed: '已接单',
  cooking: '备料中',
  serving: '开席中',
  done: '已收席',
  cancelled: '已取消',
}

const grouped = computed(() => {
  const out: { date: string; items: BanquetSummary[] }[] = []
  for (const b of props.banquets) {
    const last = out[out.length - 1]
    if (last && last.date === b.event_date) last.items.push(b)
    else out.push({ date: b.event_date, items: [b] })
  }
  return out
})
</script>

<template>
  <div v-if="banquets.length === 0" class="empty">还没有宴席单</div>
  <div v-else class="stack">
    <div v-for="g in grouped" :key="g.date">
      <div class="row spread" style="margin-bottom: 8px">
        <span class="chip" :class="{ accent: g.date === activeDate }">{{ g.date }}</span>
        <span class="muted tiny">{{ g.items.length }} 场</span>
      </div>
      <div class="grid">
        <RouterLink
          v-for="b in g.items"
          :key="b.id"
          :to="b.kind === 'wedding' ? '/progress' : '/progress'"
          class="card"
          style="text-decoration: none; color: inherit"
        >
          <div class="spread" style="margin-bottom: 6px">
            <span class="chip" :class="b.kind === 'wedding' ? 'accent' : ''">{{ b.kind_label }}</span>
            <span class="chip" :class="b.status === 'done' ? 'green' : ''">{{ statusLabel[b.status] || b.status }}</span>
          </div>
          <div style="font-size: 16px; font-weight: 700">{{ b.host_name }} 家</div>
          <div class="muted tiny" style="margin: 2px 0 8px">
            {{ b.address || '未填地址' }} · 单号 {{ b.code }}
          </div>
          <div class="row tight">
            <span class="chip">{{ b.tables + b.extra_tables }} 桌</span>
            <span class="chip">{{ b.dish_count }} 道</span>
            <span class="chip">{{ b.stoves }} 口灶</span>
          </div>
        </RouterLink>
      </div>
    </div>
  </div>
</template>
