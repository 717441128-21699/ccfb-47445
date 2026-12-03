import { onBeforeUnmount, ref, shallowRef } from 'vue'
import type { Banquet, ServingStats, TableState } from './types'
import { api } from './api'

interface WsEvent {
  type: string
  banquet_id: number
  at: string
  data: any
}

export type ConnectionState = 'idle' | 'connecting' | 'live' | 'offline'

/**
 * 订一场宴席的实时状态。三条页面共用：
 * 帮工点了上菜，后端把事件推给同一场所有客户端，另两端不用刷新就看到。
 */
export function useBanquetFeed(banquetId: number | (() => number | null)) {
  const banquet = shallowRef<Banquet | null>(null)
  const connection = ref<ConnectionState>('connecting')
  const lastEvent = ref<WsEvent | null>(null)
  const error = ref<string | null>(null)

  let ws: WebSocket | null = null
  let retry = 0
  let timer: number | undefined
  let closed = false
  let refetchTimer: number | undefined
  const pendingRefetch = { value: false }

  function currentId(): number | null {
    const id = typeof banquetId === 'function' ? banquetId() : banquetId
    return id && id > 0 ? id : null
  }

  async function resync() {
    const id = currentId()
    if (!id) return
    try {
      banquet.value = await api.banquet(id)
      error.value = null
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    }
  }

  function scheduleRefetch() {
    if (pendingRefetch.value) return
    pendingRefetch.value = true
    refetchTimer = window.setTimeout(async () => {
      pendingRefetch.value = false
      await resync()
    }, 150)
  }

  function patchTable(tableNo: number, table: TableState | null, stats: ServingStats | null) {
    const cur = banquet.value
    if (!cur) {
      scheduleRefetch()
      return
    }
    const tables_state = cur.tables_state.map((t) => (t.table_no === tableNo && table ? { ...table } : t))
    banquet.value = {
      ...cur,
      tables_state,
      serving_stats: stats ?? cur.serving_stats,
    }
  }

  function apply(ev: WsEvent) {
    lastEvent.value = ev
    switch (ev.type) {
      case 'snapshot':
        banquet.value = ev.data as Banquet
        connection.value = 'live'
        break
      case 'serving.marked':
      case 'serving.unmarked':
        patchTable(ev.data.table_no, ev.data.table as TableState, ev.data.stats as ServingStats)
        break
      case 'tables.added':
      case 'prep.updated':
      case 'banquet.created':
      case 'banquet.status':
        scheduleRefetch()
        break
      default:
        break
    }
  }

  function connect() {
    if (closed) return
    const id = currentId()
    if (!id) return
    connection.value = banquet.value ? 'live' : 'connecting'
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
    ws = new WebSocket(`${proto}//${location.host}/ws/banquets/${id}`)
    ws.onopen = () => {
      retry = 0
      connection.value = 'live'
    }
    ws.onmessage = (msg) => {
      try {
        apply(JSON.parse(msg.data) as WsEvent)
      } catch {
        scheduleRefetch()
      }
    }
    ws.onclose = () => {
      ws = null
      if (closed) return
      connection.value = 'offline'
      retry = Math.min(retry + 1, 6)
      timer = window.setTimeout(connect, 1000 * retry)
    }
    ws.onerror = () => {
      ws?.close()
    }
  }

  function start() {
    closed = false
    const id = currentId()
    if (!id) {
      connection.value = 'idle'
      return
    }
    resync()
    connect()
  }

  function stop() {
    closed = true
    if (timer) window.clearTimeout(timer)
    if (refetchTimer) window.clearTimeout(refetchTimer)
    ws?.close()
    ws = null
  }

  onBeforeUnmount(stop)

  return { banquet, connection, lastEvent, error, start, stop, resync }
}
