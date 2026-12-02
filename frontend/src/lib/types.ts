export type Role = 'farmer' | 'consumer' | 'agent' | 'admin'

export interface Address {
  id: number
  label: string
  address_line: string
  neighbourhood?: string | null
  city?: string | null
  pincode?: string | null
  lat: number
  lng: number
  location_source: 'gps' | 'manual' | 'geocoded'
  is_default: boolean
}

export interface FarmerPrivate {
  farm_name?: string | null
  farm_address: string
  village: string
  district: string
  state: string
  pincode?: string | null
  lat: number
  lng: number
  location_source: string
  land_size_acres?: number | null
  is_small_marginal: boolean
  service_radius_km: number
  bio?: string | null
}

export interface User {
  id: number
  role: Role
  name: string
  phone: string
  email: string
  is_active: boolean
  is_demo: boolean
  preferred_language: 'en' | 'ta'
  farmer?: FarmerPrivate
  agent?: {
    vehicle_type: string
    vehicle_reg_no: string
    operating_area: string
    base_lat?: number | null
    base_lng?: number | null
    approval_status: 'pending' | 'approved' | 'rejected'
    is_available: boolean
  }
  addresses?: Address[]
  is_flagged?: boolean
  flag_reason?: string | null
}

export interface Crop {
  id: number
  name: string
  name_ta?: string | null
  category: string
  default_unit: string
  agmarknet_name?: string | null
  varieties: { id: number; name: string }[]
}

export interface FarmerPublic {
  id: number
  name: string
  farm_name?: string | null
  village: string
  district: string
  state: string
  is_small_marginal: boolean
  approx_lat: number
  approx_lng: number
  distance_km?: number
  is_demo?: boolean
  reliability?: Reliability
}

export interface Reliability {
  score: number
  completed_orders: number
  failed_orders: number
  rating_avg: number | null
  rating_count: number
  is_new: boolean
}

export interface Listing {
  id: number
  batch_code: string
  crop: { id: number; name: string; name_ta?: string | null }
  variety: string | null
  variety_id: number | null
  unit: string
  quantity_available: number
  quantity_total?: number
  quantity_reserved?: number
  quantity_sold?: number
  price_per_unit: number
  harvest_date: string
  is_harvested: boolean
  valid_until: string
  fulfilment_mode: string
  min_order_qty: number
  description?: string | null
  photo_url?: string | null
  status: string
  is_listed: boolean
  is_demo: boolean
  farmer: FarmerPublic
}

export interface DemandRequest {
  id: number
  crop: { id: number; name: string; name_ta?: string | null }
  variety: string | null
  quantity: number
  unit: string
  budget_per_unit?: number | null
  required_date: string
  window_start?: string | null
  window_end?: string | null
  fulfilment_preference: string
  allow_partial: boolean
  search_radius_km: number
  neighbourhood?: string | null
  status: string
  quantity_confirmed: number
  eligible_farmer_count: number
  notes?: string | null
  expires_at: string
  created_at: string
  offer_count: number
  is_demo: boolean
  address_line?: string
  lat?: number
  lng?: number
  approx_lat?: number
  approx_lng?: number
  distance_km?: number
  remaining_quantity?: number
  my_offer?: Offer | null
  notify_when_available?: boolean
}

export interface Offer {
  id: number
  request_id?: number | null
  group_id?: number | null
  batch_id?: number | null
  crop: string
  variety?: string | null
  unit: string
  quantity_offered: number
  quantity_selected: number
  price_per_unit: number
  harvest_date: string
  estimated_fulfilment_at: string
  expires_at: string
  note?: string | null
  status: string
  created_at: string
  farmer: FarmerPublic
  ranking?: Ranking
}

export interface Ranking {
  offer_id: number
  score: number
  rank: number
  factors: Record<string, number>
  weights: Record<string, number>
  distance_km: number
  reliability: Reliability
  meets_deadline: boolean
}

export interface Group {
  id: number
  code: string
  title: string
  crop: { id: number; name: string; name_ta?: string | null }
  variety?: string | null
  unit: string
  neighbourhood: string
  lat: number
  lng: number
  join_radius_km: number
  farmer_radius_km: number
  target_quantity?: number | null
  min_participants: number
  min_total_quantity: number
  join_deadline: string
  offer_deadline: string
  fulfilment_date: string
  window_start?: string | null
  window_end?: string | null
  status: string
  participant_count: number
  total_quantity: number
  minimums_met: boolean
  creator_id: number
  price_ceiling_median?: number | null
  offer_count: number
  best_offer_price?: number | null
  my_participation?: { quantity: number; max_price_per_unit: number; status: string; quantity_allocated: number } | null
  is_creator?: boolean
  distance_km?: number
  can_join?: boolean
  offers?: Offer[]
  my_offer?: Offer | null
  is_demo: boolean
}

export interface OrderItem {
  id: number
  crop: string
  crop_ta?: string | null
  variety?: string | null
  quantity: number
  unit: string
  price_per_unit: number
  line_total: number
  batch_code?: string | null
}

export interface Assignment {
  id: number
  status: string
  agent_name?: string | null
  agent_phone?: string | null
  agent_fee?: number | null
  tracking_active: boolean
  last_lat?: number | null
  last_lng?: number | null
  last_location_at?: string | null
  accepted_at?: string | null
  picked_up_at?: string | null
  delivered_at?: string | null
  assigned_by_admin?: boolean
}

export interface SubOrder {
  id: number
  order_id: number
  order_code: string
  status: string
  goods_total: number
  delivery_fee: number
  distance_km?: number | null
  confirm_deadline?: string | null
  cancel_reason?: string | null
  created_at: string
  confirmed_at?: string | null
  collected_at?: string | null
  delivered_at?: string | null
  farmer: FarmerPublic
  offer_id?: number | null
  items: OrderItem[]
  fulfilment_preference: string
  delivery_date?: string | null
  window_start?: string | null
  window_end?: string | null
  delivery_otp?: string
  pickup_qr_token?: string
  consumer?: { name: string; area?: string | null }
  pickup?: { lat: number; lng: number; address: string; village: string; farmer_phone?: string | null }
  dropoff?: { lat: number; lng: number; address: string; consumer_name: string; consumer_phone: string }
  assignment?: Assignment
  events?: OrderEvent[]
}

export interface OrderEvent {
  id?: number
  suborder_id?: number | null
  from: string | null
  to: string
  actor_role?: string | null
  note?: string | null
  at: string
}

export interface Order {
  id: number
  order_code: string
  source: string
  status: string
  request_id?: number | null
  group_id?: number | null
  payment_method: string
  payment_status: string
  goods_total: number
  delivery_fee: number
  platform_fee: number
  total: number
  refund_amount: number
  delivery_date?: string | null
  window_start?: string | null
  window_end?: string | null
  fulfilment_preference: string
  created_at: string
  is_demo: boolean
  suborders: SubOrder[]
  delivery_address?: string
  delivery_lat?: number
  delivery_lng?: number
  consumer?: { id: number; name: string; phone: string }
  events?: OrderEvent[]
}

export interface Notification {
  id: number
  kind: string
  title: string
  body: string
  link?: string | null
  is_read: boolean
  created_at: string
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export interface ForecastPoint {
  date: string
  p10: number
  p50: number
  p90: number
}
