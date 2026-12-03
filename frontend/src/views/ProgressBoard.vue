<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import type { BanquetSummary } from '../types'
import { api } from '../api'
import { useCatalog } from '../useCatalog'
import { useBanquetFeed } from '../useBanquetFeed'
import LiveProgress from '../components/LiveProgress.vue'

const route = useRoute()
const { load } = useCatalog()
const list = ref<BanquetSummary[]>([])
const selectedId = ref<number | null>(route.query.banquet ? Number(route.query.banquet) : null)
const feed = useBanquetFeed(() => selectedId.value)
const error = ref<string | null>(null)

const active = computed(() => feed.banquet.value)

async function loadList() {
  list.value = await api.banquets()
}

async function open(id: number) {
  selectedId.value = id
  feed.stop()
  feed.start()
  await feed.resync()
}

onMounted(async () => {
  await load()
  await loadList()
  if (selectedId.value && !list.value.some((b) => b.id === selectedId.value)) {
    selectedId.value = null
  }
  if (!selectedId.value && list.value.length) {
    const today = new Date().toISOString().slice(0, 10)
    const pick =
      list.value.find((b) => b.event_date === today && b.status !== 'done') ??
      list.value.find((b) => b.status === 'serving') ??
      list.value.at(-1)
    if (pick) await open(pick.id)
  } else if (selectedId.value) {
    feed.start()
    await feed.resync()
  }
})
</script>

<template>
  <div class="stack">
    <section class="card">
      <div class="spread">
        <div>
          <div class="section-title">厨师长 / 主家端 · 全场进度</div>
          <div class="muted tiny" style="margin-top: 3px">哪一桌上到第几道，谁点的上菜，这里实时跟着走</div>
        </div>
        <select
          class="input"
          style="max-width: 280px"
          :value="selectedId ?? ''"
          @change="open(Number(($event.target as HTMLSelectElement).value))"
        >
          <option value="" disabled>选一场</option>
          <option v-for="b in list" :key="b.id" :value="b.id">
            {{ b.event_date }} · {{ b.host_name }} 家 · {{ b.kind_label }}
          </option>
        </select>
      </div>
      <div v-if="feed.error.value" class="alert error" style="margin-top: 10px">{{ feed.error.value }}</div>
    </section>

    <LiveProgress v-if="active" :banquet="active" :connection="feed.connection.value" />
    <div v-else class="card empty">还没有宴席单，先去主家点菜页下一单</div>
  </div>
</template>
