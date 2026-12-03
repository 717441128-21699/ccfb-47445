<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '../api'
import type { Banquet, BanquetSummary } from '../types'
import { useCatalog } from '../useCatalog'
import PurchaseTable from '../components/PurchaseTable.vue'
import ConnectionPill from '../components/ConnectionPill.vue'
import { useBanquetFeed } from '../useBanquetFeed'

const route = useRoute()
const router = useRouter()
const { catalog, load } = useCatalog()

const list = ref<BanquetSummary[]>([])
const selectedId = ref<number | null>(
  route.query.banquet ? Number(route.query.banquet) : null,
)
const feed = useBanquetFeed(() => selectedId.value)
const active = ref<Banquet | null>(null)
const busy = ref(false)
const error = ref<string[]>([])
const notice = ref<string[]>([])

const note = ref('')
const tableDetail = ref<{ table_no: number; restrictions: string[] }[]>([])
const extraTables = ref(1)
const extraResult = ref<Banquet['extra_orders'][number] | null>(null)
const showPurchase = ref<'main' | 'extra'>('main')

const restrictions = computed(() => catalog.value?.restrictions ?? [])

function closeNotice(msg: string) {
  notice.value = [...notice.value, msg]
  window.setTimeout(() => {
    notice.value = notice.value.filter((n) => n !== msg)
  }, 2200)
}

async function loadList() {
  list.value = await api.banquets()
}

async function openBanquet(id: number) {
  selectedId.value = id
  router.replace({ path: '/chef', query: { banquet: String(id) } })
  feed.stop()
  feed.start()
  await refresh()
}

async function refresh() {
  if (!selectedId.value) return
  try {
    active.value = await api.banquet(selectedId.value)
    syncForm()
  } catch (e) {
    error.value = e instanceof ApiError ? e.errors : [String(e)]
  }
}

function syncForm() {
  const b = active.value
  if (!b) return
  note.value = b.head_chef_note
  tableDetail.value = b.tables_state
    .filter((t) => !t.is_extra)
    .map((t) => ({ table_no: t.table_no, restrictions: [...t.restrictions] }))
}

function toggleRestriction(tableNo: number, key: string) {
  const row = tableDetail.value.find((t) => t.table_no === tableNo)
  if (!row) return
  row.restrictions = row.restrictions.includes(key)
    ? row.restrictions.filter((k) => k !== key)
    : [...row.restrictions, key]
}

async function savePrep() {
  if (!selectedId.value) return
  busy.value = true
  error.value = []
  try {
    await api.updatePrep(selectedId.value, {
      tables: tableDetail.value.length,
      tables_detail: tableDetail.value,
      head_chef_note: note.value,
    })
    await refresh()
    closeNotice('备料单和采购单已重算')
  } catch (e) {
    error.value = e instanceof ApiError ? e.errors : [String(e)]
  } finally {
    busy.value = false
  }
}

function printPurchase() {
  document.body.classList.add('printing')
  window.print()
  window.setTimeout(() => document.body.classList.remove('printing'), 500)
}

async function doAddTables() {
  if (!selectedId.value) return
  busy.value = true
  error.value = []
  try {
    const b = await api.addExtraTables(selectedId.value, extraTables.value)
    extraResult.value = b.extra_orders.at(-1) ?? null
    showPurchase.value = 'extra'
    await refresh()
  } catch (e) {
    error.value = e instanceof ApiError ? e.errors : [String(e)]
  } finally {
    busy.value = false
  }
}

watch(selectedId, () => feed.resync())

onMounted(async () => {
  await load()
  await loadList()
  if (selectedId.value && !list.value.some((b) => b.id === selectedId.value)) {
    selectedId.value = null
  }
  if (!selectedId.value && list.value.length) {
    const pick =
      list.value.find((b) => b.status === 'serving') ??
      list.value.find((b) => b.event_date >= new Date().toISOString().slice(0, 10)) ??
      list.value.at(-1)
    if (pick) {
      selectedId.value = pick.id
      router.replace({ path: '/chef', query: { banquet: String(pick.id) } })
    }
  }
  if (selectedId.value) {
    feed.start()
    await refresh()
  }
})

watch(
  () => feed.banquet.value,
  (b) => {
    if (b) active.value = b
  },
)
</script>

<template>
  <div class="stack">
    <section class="card no-print">
      <div class="spread">
        <div>
          <div class="section-title">厨师长端 · 选一场</div>
          <div class="muted tiny" style="margin-top: 3px">按桌数和菜单生成备料单，再分到四个市场下单</div>
        </div>
        <button class="btn small" @click="loadList">刷新单子</button>
      </div>
      <div class="grid" style="margin-top: 10px">
        <button
          v-for="b in list"
          :key="b.id"
          class="btn"
          style="text-align: left"
          :class="{ primary: b.id === selectedId }"
          @click="openBanquet(b.id)"
        >
          <b>{{ b.host_name }} 家</b> · {{ b.kind_label }} · {{ b.event_date }}<br />
          <span class="tiny" style="opacity: 0.75">
            {{ b.tables + b.extra_tables }} 桌 · {{ b.dish_count }} 道 · {{ b.stoves }} 口灶 · {{ b.address }}
          </span>
        </button>
      </div>
      <div v-if="list.length === 0" class="empty">还没有单子，先去主家点菜页下一单</div>
    </section>

    <div v-if="error.length" class="alert error">
      <ul><li v-for="e in error" :key="e">{{ e }}</li></ul>
    </div>

    <template v-if="active">
      <section class="card print-hide">
        <div class="spread">
          <div>
            <h2 style="font-size: 20px">{{ active.host_name }} 家 · {{ active.kind_label }}</h2>
            <div class="muted tiny">
              {{ active.event_date }} · {{ active.total_tables }} 桌（含加桌 {{ active.extra_tables }}）· 单号 {{ active.code }}
            </div>
          </div>
          <div class="row tight">
            <ConnectionPill :state="feed.connection.value" />
            <span class="chip">{{ active.stoves.stoves }} 口灶</span>
          </div>
        </div>
        <div class="row tight" style="margin-top: 10px">
          <span v-for="g in active.menu.groups" :key="g.category" class="chip">{{ g.label }} {{ g.dish_ids.length }}</span>
          <span class="chip green">头菜 {{ (catalog?.dishes ?? []).find((d) => d.id === active!.menu.serve_order[0])?.name }}</span>
          <span class="chip green">压轴 {{ (catalog?.dishes ?? []).find((d) => d.id === active!.menu.serve_order[active!.menu.serve_order.length - 1])?.name }}</span>
        </div>
      </section>

      <section class="card print-hide">
        <div class="spread" style="margin-bottom: 8px">
          <span class="section-title">改桌数与忌口</span>
          <span class="muted tiny">标了忌口的桌，菜单自动换菜，只影响那几桌</span>
        </div>
        <div class="scroll-x">
          <table class="data">
            <thead>
              <tr>
                <th>桌号</th>
                <th v-for="r in restrictions" :key="r.key">{{ r.label }}</th>
                <th>这一桌换成</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in active.tables_state.filter((x) => !x.is_extra)" :key="t.table_no">
                <td><b>{{ t.table_no }}</b></td>
                <td v-for="r in restrictions" :key="r.key">
                  <input
                    type="checkbox"
                    :checked="tableDetail.find((d) => d.table_no === t.table_no)?.restrictions.includes(r.key)"
                    @change="toggleRestriction(t.table_no, r.key)"
                  />
                </td>
                <td class="tiny">
                  <span v-if="t.replacements.length">
                    <span v-for="x in t.replacements" :key="x.from" class="chip tiny" style="margin-right: 3px">
                      {{ x.from }}→{{ x.to }}
                    </span>
                  </span>
                  <span v-else class="muted">照原菜单</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="field" style="margin-top: 12px">
          <label>厨师长备注</label>
          <textarea v-model="note" class="input" placeholder="例：5、6 桌老人忌辣；ef 加两桌留余量"></textarea>
        </div>
        <div class="row" style="margin-top: 10px">
          <button class="btn primary" :disabled="busy" @click="savePrep">
            {{ busy ? '正在算…' : '重算备料单和采购单' }}
          </button>
          <span class="muted tiny">共 {{ tableDetail.length }} 桌</span>
        </div>
      </section>

      <section class="card" v-if="active.prep">
        <div class="spread" style="margin-bottom: 8px">
          <span class="section-title">备料单</span>
          <span class="chip">按 {{ tableDetail.length }} 桌 + 余 {{ active.prep.reserve_tables }} 桌</span>
        </div>
        <div class="alert" v-if="active.prep.warnings.length" style="margin-bottom: 10px">
          <ul><li v-for="w in active.prep.warnings" :key="w">{{ w }}</li></ul>
        </div>
        <div class="scroll-x">
          <table class="data">
            <thead>
              <tr><th>菜</th><th class="num">要做的桌数</th><th class="num">余量</th></tr>
            </thead>
            <tbody>
              <tr v-for="(u, name) in active.prep.dish_usage" :key="name">
                <td>{{ name }}</td>
                <td class="num">{{ u.tables }}</td>
                <td class="num muted">+{{ u.reserve }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <hr class="rule" />
        <div class="row" style="margin-bottom: 8px">
          <button class="btn small" :class="{ primary: showPurchase === 'main' }" @click="showPurchase = 'main'">
            开席前采购单
          </button>
          <button
            class="btn small"
            :class="{ primary: showPurchase === 'extra' }"
            v-if="active.extra_orders.length"
            @click="showPurchase = 'extra'"
          >
            临时加桌补采购单（{{ active.extra_orders.length }}）
          </button>
        </div>
        <div class="row tight" style="margin-bottom: 8px" v-if="showPurchase === 'main'">
          <button class="btn small" @click="printPurchase">打印这张采购单</button>
          <span class="muted tiny">手机上可以直接截图发到菜市场的群里</span>
        </div>
        <div class="print-head">
          <b>{{ active.host_name }} 家 · {{ active.kind_label }} · {{ active.event_date }}</b>
          <span> {{ active.total_tables }} 桌 · 单号 {{ active.code }}</span>
        </div>
        <PurchaseTable v-if="showPurchase === 'main'" :purchase="active.prep.purchase" />
        <template v-else>
          <div v-for="o in active.extra_orders.slice().reverse()" :key="o.id" class="stack" style="margin-bottom: 12px">
            <div class="spread">
              <span class="chip accent">加 {{ o.tables }} 桌 · {{ o.created_at.slice(0, 16).replace('T', ' ') }}</span>
              <span class="chip" :class="o.purchase.fully_covered_by_stock ? 'green' : 'warn'">
                {{ o.purchase.fully_covered_by_stock ? '备料余量够，不用补买' : '余量不够，补买这些' }}
              </span>
            </div>
            <details v-if="o.purchase.used_from_stock.length" class="tiny muted">
              <summary style="cursor: pointer">
                先从余量里取了 {{ o.purchase.used_from_stock.length }} 样料（点开看明细）
              </summary>
              <div class="row tight" style="margin-top: 6px">
                <span v-for="s in o.purchase.used_from_stock" :key="s.ingredient_id" class="chip tiny">
                  {{ s.name }} {{ Math.round(s.grams) }} 克
                </span>
              </div>
            </details>
            <div v-if="o.purchase.shortage_items.length" class="tiny muted">
              余量不够、要现买的 {{ o.purchase.shortage_items.length }} 样：
              <span v-for="s in o.purchase.shortage_items" :key="s.ingredient_id" class="chip tiny warn" style="margin-right: 3px">
                {{ s.name }} {{ Math.round(s.grams) }} 克
              </span>
            </div>
            <PurchaseTable v-if="o.purchase.purchase.items.length" :purchase="o.purchase.purchase" title="补采购单" compact />
            <div v-else class="alert ok">这一单全靠备料余量顶上，不用再跑市场</div>
          </div>
        </template>
      </section>

      <section class="card print-hide">
        <div class="spread" style="margin-bottom: 8px">
          <span class="section-title">开席当天临时加桌</span>
          <span class="muted tiny">先用备料单里的余量，不够的才进补采购单</span>
        </div>
        <div class="row">
          <input v-model.number="extraTables" type="number" min="1" max="100" class="input" style="max-width: 120px" />
          <button class="btn primary" :disabled="busy" @click="doAddTables">加桌并算补采购</button>
          <span class="muted tiny">当前 {{ active.total_tables }} 桌</span>
        </div>
      </section>

      <section class="card no-print">
        <div class="spread">
          <span class="section-title">交给帮工开席</span>
          <RouterLink class="btn" :to="{ path: '/serve', query: { banquet: String(active.id) } }">打开出菜端</RouterLink>
        </div>
        <div class="row tight" style="margin-top: 8px">
          <button class="btn" @click="api.setStatus(active.id, 'cooking').then(refresh)">备料中</button>
          <button class="btn primary" @click="api.setStatus(active.id, 'serving').then(refresh)">开席</button>
          <button class="btn" @click="api.setStatus(active.id, 'done').then(refresh)">收席</button>
        </div>
      </section>
    </template>

    <div v-if="notice.length" class="alert inline ok" style="position: fixed; left: 16px; right: 16px; bottom: 20px; z-index: 20">
      {{ notice[notice.length - 1] }}
    </div>
  </div>
</template>
