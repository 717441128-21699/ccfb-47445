<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api, ApiError } from '../api'
import { useCatalog } from '../useCatalog'
import type { Banquet, MenuCheck, Preset } from '../types'

const router = useRouter()
const { catalog, load } = useCatalog()

const hostName = ref('')
const address = ref('')
const kind = ref<'wedding' | 'funeral'>('wedding')
const eventDate = ref(defaultDate())
const tables = ref(20)
const selected = ref<string[]>([])
const note = ref('')
const check = ref<MenuCheck | null>(null)
const submitting = ref(false)
const errors = ref<string[]>([])
const done = ref<Banquet | null>(null)
// 主家自己标忌口：{"3": ["spicy"], "7": ["peanut"]}
const restricted = ref<Record<string, string[]>>({})
const restrictTableNo = ref(1)
const schedule = ref<{ used: number; inventory: number; free: number } | null>(null)

function defaultDate() {
  const d = new Date()
  d.setDate(d.getDate() + 7)
  return d.toISOString().slice(0, 10)
}

const presets = computed<Preset[]>(() => catalog.value?.presets ?? [])
const kindPresets = computed(() => presets.value.filter((p) => p.kind === kind.value))

const groups = computed(() => {
  const cat = catalog.value?.categories
  if (!cat) return []
  return (['cold', 'hot', 'soup', 'dessert'] as const).map((c) => ({
    key: c,
    label: cat[c],
    dishes: (catalog.value?.dishes ?? []).filter((d) => d.category === c),
  }))
})

const order = computed(() => (check.value?.serve_order ?? []).filter((d) => selected.value.includes(d.dish_id)))

const totalPrice = computed(() => {
  const dishes = catalog.value?.dishes ?? []
  return selected.value.reduce((sum, id) => sum + (dishes.find((d) => d.id === id)?.price_cents ?? 0), 0)
})

const perTable = computed(() => totalPrice.value / 100)
const wholeOrder = computed(() => (totalPrice.value / 100) * Math.max(tables.value, 1))

function toggle(id: string) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((x) => x !== id)
    : [...selected.value, id]
}

function applyPreset(p: Preset) {
  kind.value = p.kind
  selected.value = [...p.dish_ids]
}

async function runCheck() {
  errors.value = []
  if (!catalog.value) return
  if (selected.value.length === 0) {
    check.value = null
    return
  }
  try {
    check.value = await api.checkMenu(kind.value, selected.value)
  } catch (e) {
    errors.value = e instanceof ApiError ? e.errors : [String(e)]
  }
}

let debounce: number | undefined
watch([selected, kind], () => {
  window.clearTimeout(debounce)
  debounce = window.setTimeout(runCheck, 120)
})

watch(
  kind,
  async (k) => {
    const p = presets.value.find((x) => x.kind === k)
    if (p && selected.value.length === 0) applyPreset(p)
    if (eventDate.value) await loadSchedule()
  },
)

async function loadSchedule() {
  try {
    schedule.value = await api.schedule(eventDate.value)
  } catch {
    schedule.value = null
  }
}
watch(eventDate, loadSchedule)

async function submit() {
  errors.value = []
  submitting.value = true
  try {
    const tables_detail = Object.entries(restricted.value)
      .filter(([, keys]) => keys.length > 0)
      .map(([no, keys]) => ({ table_no: Number(no), restrictions: keys }))
      .filter((t) => t.table_no >= 1 && t.table_no <= tables.value)
    const b = await api.createBanquet({
      host_name: hostName.value.trim(),
      kind: kind.value,
      event_date: eventDate.value,
      address: address.value.trim(),
      tables: tables.value,
      dish_ids: selected.value,
      tables_detail,
    })
    done.value = b
  } catch (e) {
    errors.value = e instanceof ApiError ? e.errors : [e instanceof Error ? e.message : String(e)]
  } finally {
    submitting.value = false
  }
}

function toggleTableRestriction(tableNo: number, key: string) {
  const cur = restricted.value[String(tableNo)] ?? []
  const next = cur.includes(key) ? cur.filter((k) => k !== key) : [...cur, key]
  restricted.value = { ...restricted.value, [String(tableNo)]: next }
}

function goChef(id: number) {
  router.push({ path: '/chef', query: { banquet: String(id) } })
}

onMounted(async () => {
  await load()
  const p = presets.value.find((x) => x.kind === kind.value)
  if (p) applyPreset(p)
  await loadSchedule()
})
</script>

<template>
  <div v-if="done" class="stack">
    <section class="card">
      <div class="alert ok">
        <b>接单成功，单号 {{ done.code }}</b>
        <span>
          {{ done.event_date }} · {{ done.host_name }} 家 · {{ done.kind_label }} · {{ done.tables }} 桌 ·
          {{ done.menu.serve_order.length }} 道 · 要支 {{ done.stoves.stoves }} 口灶
        </span>
      </div>
      <div class="row" style="margin-top: 12px">
        <button class="btn primary" @click="goChef(done.id)">交给厨师长备料</button>
        <RouterLink class="btn" :to="{ path: '/serve', query: { banquet: String(done.id) } }">去看开席出菜</RouterLink>
        <button class="btn ghost" @click="done = null">再下一单</button>
      </div>
      <hr class="rule" />
      <div class="section-title" style="margin-bottom: 8px">上菜顺序（按当地规矩排好）</div>
      <div class="row tight">
        <span v-for="d in done.menu.serve_order" :key="d" class="chip">
          {{ done.menu.order_index[d] }}. {{ (catalog?.dishes ?? []).find((x) => x.id === d)?.name }}
        </span>
      </div>
    </section>
  </div>

  <div v-else class="stack">
    <section class="card">
      <div class="section-title" style="margin-bottom: 10px">先把日子、桌数定了</div>
      <div class="grid">
        <div class="field">
          <label>主家称呼</label>
          <input v-model="hostName" class="input" placeholder="例：李渡镇张德贵" />
        </div>
        <div class="field">
          <label>办事地点</label>
          <input v-model="address" class="input" placeholder="例：双河村三组院坝" />
        </div>
        <div class="field">
          <label>日子</label>
          <input v-model="eventDate" type="date" class="input" @change="loadSchedule" />
        </div>
        <div class="field">
          <label>桌数</label>
          <input v-model.number="tables" type="number" min="1" max="200" class="input" />
        </div>
        <div class="field">
          <label>宴席类型</label>
          <div class="row tight">
            <button class="btn" :class="{ primary: kind === 'wedding' }" @click="kind = 'wedding'">喜宴（红事）</button>
            <button class="btn" :class="{ primary: kind === 'funeral' }" @click="kind = 'funeral'">白事</button>
          </div>
        </div>
      </div>

      <div
        v-if="schedule"
        class="alert inline"
        :class="schedule.free <= 0 ? 'warn' : 'ok'"
        style="margin-top: 12px"
      >
        <b>当天班子灶口</b>
        <span>
          共 {{ schedule.inventory }} 口，已排 {{ schedule.used }} 口，还剩 {{ schedule.free }} 口
          <template v-if="selected.length && check">
            ；这单要 {{ check.stoves.stoves }} 口
            <b v-if="check.stoves.stoves > schedule.free" style="color: var(--danger)">，排不下</b>
          </template>
        </span>
      </div>
    </section>

    <section class="card">
      <div class="spread" style="margin-bottom: 10px">
        <div class="section-title">点菜（{{ kind === 'wedding' ? '喜宴' : '白事' }}）</div>
        <span class="chip accent">已选 {{ selected.length }} 道</span>
      </div>
      <div class="row tight" style="margin-bottom: 12px">
        <span class="muted tiny">现成菜单：</span>
        <button
          v-for="p in kindPresets"
          :key="p.id"
          class="btn small"
          @click="applyPreset(p)"
        >
          {{ p.name }}
        </button>
      </div>

      <div class="stack">
        <div v-for="g in groups" :key="g.key">
          <div class="tiny muted" style="margin-bottom: 6px">{{ g.label }} · {{ g.dishes.length }} 道</div>
          <div class="row tight">
            <button
              v-for="d in g.dishes"
              :key="d.id"
              class="btn small"
              :class="{ primary: selected.includes(d.id) }"
              @click="toggle(d.id)"
            >
              {{ d.name }}
              <span v-if="d.role === 'head'" class="tiny">（头菜）</span>
              <span v-if="d.role === 'finale'" class="tiny">（压轴）</span>
              <span class="tiny" style="opacity: 0.7">¥{{ (d.price_cents / 100).toFixed(0) }}</span>
            </button>
          </div>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="section-title" style="margin-bottom: 10px">当地规矩核对</div>
      <div v-if="errors.length" class="alert error" style="margin-bottom: 10px">
        <ul>
          <li v-for="e in errors" :key="e">{{ e }}</li>
        </ul>
      </div>
      <div v-if="check">
        <div v-if="check.errors.length" class="alert error">
          <ul>
            <li v-for="e in check.errors" :key="e">{{ e }}</li>
          </ul>
          <span class="tiny">按上面的提示调整，调整前不能下单</span>
        </div>
        <div v-else class="alert inline ok">规矩都对得上，可以下单</div>
        <div v-if="check.warnings.length" class="alert warn" style="margin-top: 8px">
          <ul>
            <li v-for="w in check.warnings" :key="w">{{ w }}</li>
          </ul>
        </div>

        <hr class="rule" />
        <div class="spread">
          <span class="muted tiny">头菜第一道，鱼倒数第二，压轴最末</span>
          <span class="chip">{{ check.dish_count }} 道 · {{ check.counts.cold }} 凉 / {{ check.counts.hot }} 热 / {{ check.counts.soup }} 汤 / {{ check.counts.dessert }} 甜</span>
        </div>
        <div class="row tight" style="margin: 8px 0">
          <span v-for="d in order" :key="d.dish_id" class="chip" :class="d.is_fish ? 'green' : d.role !== 'normal' ? 'accent' : ''">
            {{ d.index }}. {{ d.name }}
          </span>
        </div>
        <div class="alert inline" style="border-color: var(--line)">
          要支 <b>{{ check.stoves.stoves }}</b> 口灶（蒸 {{ check.stoves.steam_dishes }} 道、炒 {{ check.stoves.fry_dishes }} 道）
        </div>
      </div>
      <div v-else class="empty">先选几道菜</div>

      <hr class="rule" />
      <div class="spread" style="margin-bottom: 8px">
        <span class="section-title">哪几桌要忌口</span>
        <span class="muted tiny">按桌号打勾，这几桌的菜自动换成不犯忌口的同类菜</span>
      </div>
      <div class="row">
        <div class="field" style="flex: 0 0 110px">
          <label>桌号</label>
          <input v-model.number="restrictTableNo" type="number" min="1" :max="tables" class="input" />
        </div>
        <div class="row tight" style="padding-top: 18px">
          <button
            v-for="r in (catalog?.restrictions ?? [])"
            :key="r.key"
            class="btn small"
            :class="{ primary: (restricted[String(restrictTableNo)] ?? []).includes(r.key) }"
            @click="toggleTableRestriction(restrictTableNo, r.key)"
          >
            {{ r.label }}
          </button>
        </div>
      </div>
      <div class="row tight" style="margin-top: 8px">
        <span v-if="Object.values(restricted).every((k) => k.length === 0)" class="muted tiny">还没标忌口桌</span>
        <span
          v-for="(keys, no) in restricted"
          :key="no"
          v-show="keys.length"
          class="chip danger"
        >
          {{ no }} 号桌：
          <span v-for="k in keys" :key="k">{{ (catalog?.restrictions ?? []).find((r) => r.key === k)?.label }} </span>
          <button class="btn ghost small" style="min-height: auto; padding: 0 4px" @click="restricted[no] = []">×</button>
        </span>
      </div>

      <hr class="rule" />
      <div class="field">
        <label>想跟厨师长说的话（可选）</label>
        <textarea v-model="note" class="input" placeholder="例：第 5、6 桌是老人，忌辣；多备两桌"></textarea>
      </div>

      <div class="spread" style="margin-top: 14px">
        <div>
          <div class="muted tiny">每桌菜金约</div>
          <div style="font-size: 20px; font-weight: 700">¥{{ perTable.toFixed(0) }}</div>
          <div class="muted tiny">全场约 ¥{{ wholeOrder.toFixed(0) }}（{{ tables }} 桌）</div>
        </div>
        <button
          class="btn primary big"
          :disabled="submitting || !check?.ok || !hostName.trim() || !!errors.length"
          @click="submit"
        >
          {{ submitting ? '正在下单…' : '确认下单' }}
        </button>
      </div>
    </section>
  </div>
</template>
