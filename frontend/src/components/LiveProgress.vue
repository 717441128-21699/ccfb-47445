<script setup lang="ts">
import { computed } from 'vue'
import type { Banquet } from '../types'
import { useCatalog } from '../useCatalog'
import ConnectionPill from './ConnectionPill.vue'
import type { ConnectionState } from '../useBanquetFeed'

const props = defineProps<{
  banquet: Banquet
  connection: ConnectionState
}>()

const { dishById } = useCatalog()

const stats = computed(() => props.banquet.serving_stats)
const pct = computed(() =>
  stats.value.total_doses > 0 ? Math.round((stats.value.served_doses / stats.value.total_doses) * 100) : 0,
)

const activeDish = computed(() =>
  stats.value.per_dish
    .filter((d) => d.tables_total > 0 && d.tables_done < d.tables_total)
    .sort(
      (a, b) =>
        b.tables_done / b.tables_total - a.tables_done / a.tables_total ||
        (a.order_index ?? 99) - (b.order_index ?? 99),
    )
    .slice(0, 8),
)

const finishedDish = computed(() => stats.value.per_dish.filter((d) => d.tables_total > 0 && d.tables_done >= d.tables_total))

const dinnerBreakdown = computed(() => {
  const b = props.banquet
  return [
    { label: '凉菜', n: b.menu.groups.find((g) => g.category === 'cold')?.dish_ids.length ?? 0 },
    { label: '热菜', n: b.menu.groups.find((g) => g.category === 'hot')?.dish_ids.length ?? 0 },
    { label: '汤菜', n: b.menu.groups.find((g) => g.category === 'soup')?.dish_ids.length ?? 0 },
    { label: '甜品', n: b.menu.groups.find((g) => g.category === 'dessert')?.dish_ids.length ?? 0 },
  ]
})
</script>

<template>
  <div class="stack">
    <section class="card">
      <div class="spread">
        <div>
          <div class="row tight">
            <span class="chip" :class="banquet.kind === 'wedding' ? 'accent' : ''">{{ banquet.kind_label }}</span>
            <span class="chip">{{ banquet.event_date }}</span>
            <span class="chip">{{ banquet.total_tables }} 桌</span>
            <span class="chip">{{ banquet.menu.serve_order.length }} 道</span>
          </div>
          <h2 style="margin-top: 9px; font-size: 22px">{{ banquet.host_name }} 家 · 坝坝宴</h2>
          <div class="muted tiny" style="margin-top: 3px">
            {{ banquet.address || '未填地址' }} · 单号 {{ banquet.code }}
            <span v-if="banquet.head_chef_note"> · 备注：{{ banquet.head_chef_note }}</span>
          </div>
        </div>
        <ConnectionPill :state="connection" />
      </div>

      <hr class="rule" />

      <div class="grid">
        <div>
          <div class="muted tiny">全场已上</div>
          <div style="font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums">
            {{ stats.served_doses }}<span class="muted" style="font-size: 15px"> / {{ stats.total_doses }} 道次</span>
          </div>
        </div>
        <div>
          <div class="muted tiny">上齐的桌</div>
          <div style="font-size: 26px; font-weight: 700; font-variant-numeric: tabular-nums">
            {{ stats.tables_done }}<span class="muted" style="font-size: 15px"> / {{ stats.tables_total }} 桌</span>
          </div>
        </div>
        <div>
          <div class="muted tiny">灶口</div>
          <div style="font-size: 26px; font-weight: 700"> {{ banquet.stoves.stoves }} 口</div>
          <div class="muted tiny">
            蒸 {{ banquet.stoves.steam_dishes }} · 炒 {{ banquet.stoves.fry_dishes }}
          </div>
        </div>
      </div>

      <div style="margin-top: 12px">
        <div class="progress"><span :style="{ width: pct + '%' }" /></div>
        <div class="spread tiny muted" style="margin-top: 5px">
          <span>整体进度 {{ pct }}%</span>
          <span>{{ banquet.status === 'serving' ? '正在开席' : banquet.status === 'done' ? '已收席' : '' }}</span>
        </div>
      </div>
    </section>

    <section class="card">
      <div class="section-title" style="margin-bottom: 10px">出菜顺序</div>
      <div class="row tight" style="margin-bottom: 10px">
        <span v-for="g in banquet.menu.groups" :key="g.category" class="chip">
          {{ g.label }} {{ g.dish_ids.length }} 道
        </span>
        <span class="chip green">头菜：{{ dishById.get(banquet.menu.serve_order[0])?.name }}</span>
        <span class="chip green">压轴：{{ dishById.get(banquet.menu.serve_order[banquet.menu.serve_order.length - 1])?.name }}</span>
      </div>
      <div class="scroll-x">
        <table class="data">
          <thead>
            <tr>
              <th>序</th>
              <th>菜名</th>
              <th>类</th>
              <th class="num">已上桌</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in stats.per_dish" :key="d.dish_id">
              <td class="muted">{{ d.order_index ?? '换菜' }}</td>
              <td>
                {{ d.name }}
                <span v-if="!d.in_base_menu" class="chip tiny">换菜</span>
              </td>
              <td class="muted">{{ d.category_label }}</td>
              <td class="num">
                <b>{{ d.tables_done }}</b><span class="muted"> / {{ d.tables_total }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <div class="grid two">
      <section class="card">
        <div class="section-title" style="margin-bottom: 10px">正在上的菜</div>
        <div v-if="activeDish.length === 0" class="empty">都上齐了</div>
        <div v-for="d in activeDish" :key="d.dish_id" style="margin-bottom: 9px">
          <div class="spread tiny">
            <span>{{ d.name }}</span>
            <span class="muted">{{ d.tables_done }}/{{ d.tables_total }} 桌</span>
          </div>
          <div class="progress" style="margin-top: 4px">
            <span :style="{ width: (d.tables_done / Math.max(d.tables_total, 1)) * 100 + '%' }" />
          </div>
        </div>
      </section>
      <section class="card">
        <div class="section-title" style="margin-bottom: 10px">已收尾的菜</div>
        <div v-if="finishedDish.length === 0" class="empty">还没有上齐的菜</div>
        <div class="row tight">
          <span v-for="d in finishedDish" :key="d.dish_id" class="chip green">{{ d.name }}</span>
        </div>
      </section>
    </div>

    <section class="card">
      <div class="section-title" style="margin-bottom: 8px">每桌进度</div>
      <div class="muted tiny" style="margin-bottom: 8px">桌数 {{ banquet.total_tables }}，含临时加桌 {{ banquet.extra_tables }} 桌</div>
      <div class="grid" style="grid-template-columns: repeat(auto-fill, minmax(min(100%, 168px), 1fr))">
        <div
          v-for="t in banquet.tables_state"
          :key="t.table_no"
          class="card"
          style="padding: 10px; box-shadow: none"
          :style="t.done ? 'border-color: var(--green)' : ''"
        >
          <div class="spread">
            <b>{{ t.table_no }} 号桌</b>
            <span v-if="t.is_extra" class="chip tiny warn">加桌</span>
          </div>
          <div class="muted tiny" style="margin: 3px 0 6px">
            <span v-for="l in t.restriction_labels" :key="l" class="chip tiny danger" style="margin-right: 3px">{{ l }}</span>
            {{ t.done ? '已上齐' : t.next_dish_name ? '下一道：' + t.next_dish_name : '未开席' }}
          </div>
          <div class="progress"><span :style="{ width: (t.progress / Math.max(t.total_dishes, 1)) * 100 + '%' }" /></div>
          <div class="tiny muted" style="margin-top: 4px">{{ t.progress }} / {{ t.total_dishes }} 道</div>
        </div>
      </div>
    </section>
  </div>
</template>
