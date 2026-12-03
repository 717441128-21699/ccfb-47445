<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '../api'
import type { Banquet, BanquetSummary } from '../types'
import { useCatalog } from '../useCatalog'
import { useBanquetFeed } from '../useBanquetFeed'
import ConnectionPill from '../components/ConnectionPill.vue'

const route = useRoute()
const router = useRouter()
const { catalog, load } = useCatalog()

const list = ref<BanquetSummary[]>([])
const selectedId = ref<number | null>(route.query.banquet ? Number(route.query.banquet) : null)
const staffName = ref(localStorage.getItem('served_by') || '')
const feed = useBanquetFeed(() => selectedId.value)
const error = ref<string[]>([])
const flash = ref<string>('')
const filter = ref<'all' | 'todo' | 'done'>('all')

const active = computed<Banquet | null>(() => feed.banquet.value)

const staff = computed({
  get: () => staffName.value,
  set: (v: string) => {
    staffName.value = v
    localStorage.setItem('served_by', v)
  },
})

const visibleTables = computed(() => {
  const b = active.value
  if (!b) return []
  return b.tables_state.filter((t) => {
    if (filter.value === 'todo') return !t.done
    if (filter.value === 'done') return t.done
    return true
  })
})

const overall = computed(() => {
  const b = active.value
  if (!b) return { done: 0, total: 0, pct: 0 }
  const s = b.serving_stats
  return {
    done: s.served_doses,
    total: s.total_doses,
    pct: s.total_doses ? Math.round((s.served_doses / s.total_doses) * 100) : 0,
  }
})

function dishName(id: string | null | undefined) {
  return (catalog.value?.dishes ?? []).find((d) => d.id === id)?.name ?? ''
}

async function loadList() {
  list.value = await api.banquets()
}

async function openBanquet(id: number) {
  selectedId.value = id
  router.replace({ path: '/serve', query: { banquet: String(id) } })
  feed.stop()
  feed.start()
  await feed.resync()
}

async function next(tableNo: number) {
  if (!selectedId.value) return
  error.value = []
  try {
    await api.advance(selectedId.value, tableNo, staffName.value)
  } catch (e) {
    error.value = e instanceof ApiError ? e.errors : [String(e)]
  }
}

async function undo(tableNo: number, dishId: string) {
  if (!selectedId.value) return
  try {
    await api.unserve(selectedId.value, tableNo, dishId)
  } catch (e) {
    error.value = e instanceof ApiError ? e.errors : [String(e)]
  }
}

onMounted(async () => {
  await load()
  await loadList()
  if (!selectedId.value && list.value.length) {
    const today = new Date().toISOString().slice(0, 10)
    const pick =
      list.value.find((b) => b.event_date === today && b.status !== 'done') ??
      list.value.find((b) => b.event_date >= today && b.status !== 'done') ??
      list.value.at(-1)
    if (pick) {
      selectedId.value = pick.id
      router.replace({ path: '/serve', query: { banquet: String(pick.id) } })
    }
  }
  feed.start()
  await feed.resync()
})

watch(
  () => feed.lastEvent.value,
  (ev) => {
    if (!ev) return
    if (ev.type === 'serving.marked') {
      flash.value = `${ev.data.table_no} 号桌上「${ev.data.dish_name}」`
      window.setTimeout(() => (flash.value = ''), 1600)
    }
  },
)
</script>

<template>
  <div class="stack">
    <section class="card">
      <div class="spread">
        <div>
          <div class="section-title">帮工端 · 开席出菜</div>
          <div class="muted tiny" style="margin-top: 3px">点了上菜，厨师长和主家那边马上看到</div>
        </div>
        <ConnectionPill :state="feed.connection.value" />
      </div>

      <div class="row" style="margin-top: 10px">
        <div class="field" style="flex: 1 1 200px">
          <label>这是我（帮工）</label>
          <input v-model="staff" class="input" placeholder="例：王小妹" maxlength="40" />
        </div>
        <div class="field" style="flex: 2 1 260px">
          <label>选一场宴席</label>
          <select class="input" :value="selectedId ?? ''" @change="openBanquet(Number(($event.target as HTMLSelectElement).value))">
            <option value="" disabled>选一场</option>
            <option v-for="b in list" :key="b.id" :value="b.id">
              {{ b.event_date }} · {{ b.host_name }} 家 · {{ b.tables + b.extra_tables }} 桌
            </option>
          </select>
        </div>
      </div>
    </section>

    <div v-if="error.length" class="alert error">
      <ul><li v-for="e in error" :key="e">{{ e }}</li></ul>
    </div>

    <template v-if="active">
      <section class="card">
        <div class="spread">
          <div>
            <h2 style="font-size: 20px">{{ active.host_name }} 家 · {{ active.total_tables }} 桌</h2>
            <div class="muted tiny">{{ active.kind_label }} · {{ active.event_date }} · 共 {{ active.menu.serve_order.length }} 道</div>
          </div>
          <span class="chip accent">全场 {{ overall.pct }}%</span>
        </div>
        <div class="progress" style="margin-top: 10px">
          <span :style="{ width: overall.pct + '%' }" />
        </div>
        <div class="muted tiny" style="margin-top: 4px">已上 {{ overall.done }} / {{ overall.total }} 道次</div>

        <div class="row tight" style="margin-top: 12px">
          <button class="btn small" :class="{ primary: filter === 'all' }" @click="filter = 'all'">全部桌</button>
          <button class="btn small" :class="{ primary: filter === 'todo' }" @click="filter = 'todo'">还没上齐</button>
          <button class="btn small" :class="{ primary: filter === 'done' }" @click="filter = 'done'">已上齐</button>
        </div>
      </section>

      <div class="grid" style="grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr))">
        <section
          v-for="t in visibleTables"
          :key="t.table_no"
          class="card"
          :style="t.done ? 'border-color: var(--green)' : ''"
        >
          <div class="spread">
            <div class="row tight">
              <b style="font-size: 18px">{{ t.table_no }} 号桌</b>
              <span v-if="t.is_extra" class="chip tiny warn">临时加桌</span>
              <span v-for="l in t.restriction_labels" :key="l" class="chip tiny danger">{{ l }}</span>
            </div>
            <span class="chip" :class="t.done ? 'green' : 'accent'">{{ t.progress }}/{{ t.total_dishes }}</span>
          </div>

          <div class="progress" style="margin: 8px 0">
            <span :style="{ width: (t.progress / Math.max(t.total_dishes, 1)) * 100 + '%' }" />
          </div>

          <div v-if="t.done" class="alert inline ok" style="margin-bottom: 8px">这桌菜上齐了</div>
          <div v-else class="tiny muted" style="margin-bottom: 8px">
            下一道：<b style="color: var(--ink)">{{ t.next_dish_name }}</b>
            <span v-if="t.replacements.length"> · 这桌换过菜</span>
          </div>

          <button class="btn primary big" :disabled="t.done" @click="next(t.table_no)">
            {{ t.done ? '已上齐' : `上「${t.next_dish_name ?? ''}」` }}
          </button>

          <details style="margin-top: 9px">
            <summary class="tiny muted" style="cursor: pointer">这桌的菜单（点一下核对，可撤销）</summary>
            <div class="row tight" style="margin-top: 7px">
              <span
                v-for="(d, i) in t.menu"
                :key="d"
                class="chip tiny"
                :class="t.served_dish_ids.includes(d) ? 'green' : ''"
                @click="t.served_dish_ids.includes(d) ? undo(t.table_no, d) : null"
                style="cursor: pointer"
              >
                {{ i + 1 }}.{{ dishName(d) }}
              </span>
            </div>
            <div class="tiny muted" style="margin-top: 5px">点已上的（绿色）可撤销</div>
          </details>
        </section>
      </div>
    </template>

    <div v-if="flash" class="alert inline ok" style="position: fixed; left: 16px; right: 16px; bottom: 20px; z-index: 20; text-align: center">
      {{ flash }}
    </div>
  </div>
</template>
