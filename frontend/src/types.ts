export type Category = 'cold' | 'hot' | 'soup' | 'dessert'

export interface Dish {
  id: string
  name: string
  category: Category
  category_label: string
  cooking: 'cold' | 'steam' | 'fry' | 'simmer'
  role: 'head' | 'finale' | 'normal'
  auspicious: boolean
  is_fish: boolean
  tags: string[]
  price_cents: number
}

export interface Preset {
  id: string
  name: string
  kind: 'wedding' | 'funeral'
  note: string
  dish_ids: string[]
}

export interface Market {
  id: string
  name: string
  specialty: string
}

export interface RestrictionOption {
  key: string
  label: string
  tags: string[]
}

export interface Catalog {
  markets: Market[]
  categories: Record<Category, string>
  restrictions: RestrictionOption[]
  presets: Preset[]
  stove_inventory: number
  reserve_tables: number
  dishes: Dish[]
}

export interface PurchaseItem {
  ingredient_id: string
  name: string
  market_id: string
  market_name: string
  need_grams: number
  purchase_unit: string
  purchase_qty: number
  purchased_grams: number
  unit_price_cents: number
  cost_cents: number
  note: string
}

export interface PurchaseMarket {
  market_id: string
  market_name: string
  specialty: string
  items: PurchaseItem[]
  cost_cents: number
}

export interface Purchase {
  items: PurchaseItem[]
  markets: PurchaseMarket[]
  cost_cents: number
  item_count: number
}

export interface TablePlan {
  table_no: number
  restrictions: string[]
  menu: string[]
  replacements: { from: string; to: string }[]
  warnings: string[]
}

export interface Prep {
  table_plans: TablePlan[]
  dish_counts: Record<string, number>
  reserve_tables: number
  purchase: Purchase
  warnings: string[]
  dish_usage: Record<string, { tables: number; reserve: number }>
  computed_tables: number
}

export interface Restock {
  added_tables: number
  used_from_stock: { ingredient_id: string; name: string; grams: number }[]
  shortage_items: { ingredient_id: string; name: string; grams: number }[]
  shortage_grams: Record<string, number>
  purchase: Purchase
  fully_covered_by_stock: boolean
}

export interface TableState {
  table_no: number
  is_extra: boolean
  restrictions: string[]
  restriction_labels: string[]
  menu: string[]
  total_dishes: number
  served_count: number
  progress: number
  next_dish: string | null
  next_dish_name: string | null
  last_served_at: string | null
  done: boolean
  served_dish_ids: string[]
  replacements: { from: string; to: string }[]
  warnings: string[]
}

export interface ServingStats {
  total_doses: number
  served_doses: number
  tables_done: number
  tables_total: number
  per_dish: {
    dish_id: string
    name: string
    category: Category
    category_label: string
    in_base_menu: boolean
    order_index: number | null
    tables_done: number
    tables_total: number
  }[]
}

export interface BanquetSummary {
  id: number
  code: string
  host_name: string
  kind: 'wedding' | 'funeral'
  kind_label: string
  event_date: string
  address: string
  tables: number
  extra_tables: number
  status: string
  stoves: number
  dish_count: number
}

export interface MenuMeta {
  serve_order: string[]
  order_index: Record<string, number>
  groups: { category: Category; label: string; dish_ids: string[] }[]
}

export interface Banquet {
  id: number
  code: string
  host_name: string
  kind: 'wedding' | 'funeral'
  kind_label: string
  event_date: string
  address: string
  tables: number
  base_tables: number
  extra_tables: number
  total_tables: number
  status: string
  head_chef_note: string
  base_menu: string[]
  menu: MenuMeta
  stoves: {
    steam_dishes: number
    fry_dishes: number
    other_dishes: number
    stoves: number
  }
  prep: Prep | null
  extra_orders: { id: number; tables: number; created_at: string; purchase: Restock }[]
  tables_state: TableState[]
  serving_stats: ServingStats
}

export interface MenuCheck {
  ok: boolean
  errors: string[]
  warnings: string[]
  dish_count: number
  counts: Record<Category, number>
  stoves: Banquet['stoves']
  serve_order: {
    index: number
    dish_id: string
    name: string
    category_label: string
    role: string
    is_fish: boolean
  }[]
}

export interface Schedule {
  date: string
  inventory: number
  used: number
  free: number
  banquets: {
    id: number
    code: string
    host_name: string
    kind: string
    tables: number
    stoves: number
    steam_dishes: number
    fry_dishes: number
  }[]
}
