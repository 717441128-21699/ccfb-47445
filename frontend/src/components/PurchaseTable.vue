<script setup lang="ts">
import { computed } from 'vue'
import type { Purchase } from '../types'

const props = defineProps<{ purchase: Purchase; title?: string; compact?: boolean }>()

const yuan = (cents: number) => '¥' + (cents / 100).toFixed(2)
const total = computed(() => yuan(props.purchase.cost_cents))
const qty = (it: Purchase['items'][number]) =>
  `${it.purchase_qty} ${it.purchase_unit}`
</script>

<template>
  <div class="stack">
    <div class="spread">
      <span class="section-title">{{ title || '分市场采购单' }}</span>
      <span class="chip accent">{{ purchase.item_count }} 项 · 估 {{ total }}</span>
    </div>

    <div v-for="m in purchase.markets" :key="m.market_id" class="card" style="box-shadow: none">
      <div class="spread" style="margin-bottom: 6px">
        <div>
          <div style="font-weight: 700">{{ m.market_name }}</div>
          <div class="muted tiny">{{ m.specialty }} · {{ m.items.length }} 项</div>
        </div>
        <span class="chip">{{ yuan(m.cost_cents) }}</span>
      </div>
      <div class="scroll-x">
        <table class="data">
          <thead>
            <tr>
              <th>用料</th>
              <th class="num">需用</th>
              <th class="num">下单</th>
              <th class="num" v-if="!compact">估算</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="it in m.items" :key="it.ingredient_id">
              <td>
                {{ it.name }}
                <span v-if="it.note" class="muted tiny">（{{ it.note }}）</span>
              </td>
              <td class="num muted">{{ Math.round(it.need_grams) }} 克</td>
              <td class="num"><b>{{ qty(it) }}</b></td>
              <td class="num muted" v-if="!compact">{{ yuan(it.cost_cents) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="purchase.items.length === 0" class="empty">这一单没有需要采购的料</div>
  </div>
</template>
