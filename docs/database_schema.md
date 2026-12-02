# HarvestCircle – Database Schema

Source of truth: SQLAlchemy models in `backend/app/models/` (`users.py`, `catalog.py`, `demand.py`,
`orders.py`, `misc.py`) and the Alembic migration `backend/migrations/versions/fe88458eccbc_initial_schema.py`.
The prototype runs on SQLite; the same schema targets PostgreSQL in production (`DATABASE_URL`).
All timestamps are stored in UTC. Enums are stored as strings (`native_enum=False`) for portability.
There are **26 tables**.

## 1. Entity–relationship diagram

```mermaid
erDiagram
  users {
    int id PK
    string role "farmer|consumer|agent|admin (indexed)"
    string name
    string phone UK
    string email UK
    string password_hash "bcrypt"
    bool is_active
    bool is_flagged
    bool is_demo
    string preferred_language "en|ta"
    datetime created_at
    datetime last_login_at
  }
  farmer_profiles {
    int user_id PK,FK
    string farm_name
    text farm_address
    string village
    string district
    float lat
    float lng
    string location_source "gps|manual|geocoded"
    float land_size_acres "<=4.94 => small/marginal"
    float service_radius_km
  }
  farmer_crops {
    int id PK
    int farmer_id FK
    int crop_id FK
    int variety_id FK
    date available_from
    date available_until
    float weekly_capacity
    int lead_time_hours
  }
  consumer_addresses {
    int id PK
    int user_id FK
    string label
    text address_line
    string neighbourhood
    float lat
    float lng
    string location_source
    bool is_default
  }
  agent_profiles {
    int user_id PK,FK
    string vehicle_type
    string vehicle_reg_no UK
    string operating_area
    float base_lat
    float base_lng
    string approval_status "pending|approved|rejected"
    int approved_by FK
    bool is_available
  }
  crops {
    int id PK
    string name UK
    string name_ta
    string category
    string default_unit
    string agmarknet_name
  }
  crop_varieties {
    int id PK
    int crop_id FK
    string name "UK(crop_id,name)"
  }
  inventory_batches {
    int id PK
    string batch_code UK
    int farmer_id FK
    int crop_id FK
    int variety_id FK
    string unit
    float quantity_total "CHECK >= 0"
    float quantity_reserved "CHECK >= 0"
    float quantity_sold "CHECK >= 0"
    float price_per_unit "CHECK > 0"
    date harvest_date
    bool is_listed
    datetime valid_until
    string fulfilment_mode
    float min_order_qty
    string photo_url
    string status "active|paused|sold_out|expired"
  }
  inventory_reservations {
    int id PK
    int batch_id FK
    int suborder_id FK
    float quantity "CHECK > 0"
    string status "held|committed|released"
    datetime expires_at
    datetime resolved_at
  }
  demand_requests {
    int id PK
    int consumer_id FK
    int crop_id FK
    int variety_id FK
    float quantity "CHECK > 0"
    float budget_per_unit
    date required_date
    time window_start
    time window_end
    bool allow_partial
    float search_radius_km
    float lat
    float lng
    string status
    float quantity_confirmed
    int eligible_farmer_count
    datetime expires_at
  }
  group_purchases {
    int id PK
    string code UK
    int creator_id FK
    int crop_id FK
    string neighbourhood
    float lat
    float lng
    float join_radius_km
    float farmer_radius_km
    int min_participants
    float min_total_quantity
    datetime join_deadline
    datetime offer_deadline
    date fulfilment_date
    string status
  }
  group_participants {
    int id PK
    int group_id FK "UK(group_id,consumer_id)"
    int consumer_id FK
    float quantity "CHECK > 0"
    float max_price_per_unit "consent ceiling"
    string status
    float quantity_allocated
  }
  offers {
    int id PK
    int farmer_id FK
    int request_id FK "nullable"
    int group_id FK "nullable; CHECK one of request/group"
    int batch_id FK
    int crop_id FK
    float quantity_offered "CHECK > 0"
    float quantity_selected
    float price_per_unit "CHECK > 0"
    date harvest_date
    datetime estimated_fulfilment_at
    datetime expires_at
    string status
  }
  orders {
    int id PK
    string order_code UK
    int consumer_id FK
    string source "request|listing|group"
    int request_id FK
    int group_id FK
    text delivery_address
    float delivery_lat
    float delivery_lng
    string status
    string payment_method "simulated|cod"
    string payment_status
    float goods_total
    float delivery_fee
    float platform_fee
    float refund_amount
    string idempotency_key "UK(consumer_id,idempotency_key)"
  }
  seller_orders {
    int id PK
    int order_id FK
    int farmer_id FK
    int offer_id FK,UK
    string status
    float goods_total
    float delivery_fee
    float distance_km
    string pickup_qr_token UK
    string delivery_otp
    int otp_attempts
    datetime confirm_deadline
  }
  order_items {
    int id PK
    int suborder_id FK
    int batch_id FK
    int crop_id FK
    float quantity "CHECK > 0"
    string unit
    float price_per_unit
  }
  order_status_events {
    int id PK
    int order_id FK
    int suborder_id FK
    string from_status
    string to_status
    int actor_id FK
    string actor_role
    text note
    datetime created_at
  }
  delivery_assignments {
    int id PK
    int suborder_id FK,UK
    int agent_id FK
    string status
    float pickup_lat
    float pickup_lng
    float drop_lat
    float drop_lng
    float distance_km
    float agent_fee
    bool assigned_by_admin
    bool tracking_active
    float last_lat
    float last_lng
  }
  assignment_rejections {
    int id PK
    int assignment_id FK "UK(assignment_id,agent_id)"
    int agent_id FK
    text reason
  }
  agent_locations {
    int id PK
    int assignment_id FK
    int agent_id FK
    float lat
    float lng
    float accuracy_m
    datetime recorded_at
  }
  price_observations {
    int id PK
    string commodity "UK(commodity,market,obs_date)"
    string state
    string district
    string market
    date obs_date
    float min_price "Rs/quintal"
    float max_price
    float modal_price
    string source
  }
  price_forecasts {
    int id PK
    string commodity
    string market
    string model_version
    date data_last_date
    json horizon "[{date,p10,p50,p90}]"
    float latency_ms
  }
  reviews {
    int id PK
    int suborder_id FK "UK(suborder_id,reviewer_id)"
    int reviewer_id FK
    int farmer_id FK
    int rating "CHECK 1..5"
    text comment
  }
  complaints {
    int id PK
    int order_id FK
    int suborder_id FK
    int raised_by FK
    int against_user_id FK
    string category
    text description
    string status
    float refund_amount
    int handled_by FK
  }
  notifications {
    int id PK
    int user_id FK
    string kind
    string title
    text body
    string link
    string channel
    bool is_read
  }
  admin_actions {
    int id PK
    int admin_id FK
    string action
    string target_type
    int target_id
    text note
  }

  users ||--o| farmer_profiles : "is"
  users ||--o| agent_profiles : "is"
  users ||--o{ consumer_addresses : has
  farmer_profiles ||--o{ farmer_crops : declares
  crops ||--o{ crop_varieties : has
  crops ||--o{ farmer_crops : "declared as"
  farmer_profiles ||--o{ inventory_batches : owns
  crops ||--o{ inventory_batches : "stocked as"
  inventory_batches ||--o{ inventory_reservations : "held against"
  seller_orders ||--o{ inventory_reservations : reserves
  users ||--o{ demand_requests : raises
  demand_requests ||--o{ offers : receives
  group_purchases ||--o{ offers : receives
  group_purchases ||--o{ group_participants : has
  users ||--o{ group_participants : joins
  farmer_profiles ||--o{ offers : makes
  inventory_batches |o--o{ offers : "backs"
  users ||--o{ orders : places
  demand_requests |o--o{ orders : "results in"
  group_purchases |o--o{ orders : "results in"
  orders ||--|{ seller_orders : "split per farmer"
  farmer_profiles ||--o{ seller_orders : fulfils
  offers |o--o| seller_orders : "becomes"
  seller_orders ||--|{ order_items : contains
  inventory_batches |o--o{ order_items : "drawn from"
  orders ||--o{ order_status_events : audited
  seller_orders ||--o| delivery_assignments : "delivered via"
  users |o--o{ delivery_assignments : "agent"
  delivery_assignments ||--o{ assignment_rejections : "declined by"
  delivery_assignments ||--o{ agent_locations : "pings (active only)"
  seller_orders ||--o{ reviews : rated
  orders |o--o{ complaints : "disputed in"
  users ||--o{ notifications : receives
  users ||--o{ admin_actions : performs
```

## 2. Entities

| Table | Purpose |
|---|---|
| `users` | One row per account; `role` drives server-side RBAC. Unique phone and email. `is_demo` marks seeded demo accounts. |
| `farmer_profiles` | Farm location (lat/lng + source: GPS / manual / geocoded), land size (≤ 4.94 acres ⇒ small/marginal flag used in ranking), service radius. |
| `farmer_crops` | Declared crops with availability window, weekly capacity and lead time – lets farmers be matched before stock is harvested. |
| `consumer_addresses` | Saved delivery points (GPS or manual pin). |
| `agent_profiles` | Vehicle details (unique registration number), base location, admin approval status, availability toggle. |
| `crops`, `crop_varieties` | Catalogue with Tamil names and the AGMARKNET commodity name used to link price forecasts. |
| `inventory_batches` | Farmer stock (unit of reservation). If `is_listed`, also a public direct-purchase listing (Mechanism B). |
| `inventory_reservations` | Stock held for a seller sub-order: `held → committed` (on QR pickup) or `released` (cancel / decline / expiry). |
| `demand_requests` | Mechanism A: consumer requirement broadcast to eligible nearby farmers. |
| `group_purchases`, `group_participants` | Neighbourhood aggregation; each participant records their own quantity and **maximum price they consent to**. |
| `offers` | A farmer's response to a request or group (exactly one target enforced by CHECK). |
| `orders` | Consumer-facing order with money fields (goods, delivery fee, platform fee, refund) and idempotency key. |
| `seller_orders` | One per farmer inside an order, so stock, money and history of different farmers never mix. Holds QR token and OTP. |
| `order_items` | Line items with batch traceability. |
| `order_status_events` | Append-only audit trail of every status change (actor, role, note). |
| `delivery_assignments`, `assignment_rejections`, `agent_locations` | Delivery workflow; location pings are stored only while an assignment is active. |
| `price_observations` | Real AGMARKNET daily prices (₹/quintal) loaded from `ml/data/processed/prices_clean.csv`. |
| `price_forecasts` | Cache of GRU outputs (P10/P50/P90 for 7 days) with model version and measured latency. |
| `reviews`, `complaints` | Post-delivery feedback and dispute/refund handling. |
| `notifications` | In-app notification inbox (also pushed via WebSocket). |
| `admin_actions` | Log of administrative actions (approvals, suspensions, assignments). |

## 3. Important constraints and indexes

| Constraint / index | Table | Why it matters |
|---|---|---|
| `ck_batch_no_oversell`: `quantity_reserved + quantity_sold <= quantity_total + 0.0001` | `inventory_batches` | Database-level guarantee that stock can never be oversold, even if application code were wrong. Backed by the atomic conditional `UPDATE` in `services/inventory.py` (tested with concurrent sessions). |
| `ck_batch_total_nonneg`, `ck_batch_reserved_nonneg`, `ck_batch_sold_nonneg`, `ck_batch_price_pos` | `inventory_batches` | No negative stock, no zero/negative prices. |
| `ck_reservation_qty_pos`, `ck_item_qty_pos`, `ck_request_qty_pos`, `ck_participant_qty_pos`, `ck_offer_qty_pos`, `ck_offer_price_pos` | various | Positive quantities and prices everywhere. |
| `ck_offer_target`: `request_id IS NOT NULL OR group_id IS NOT NULL` | `offers` | Every offer answers a request or a group. |
| `uq_order_idempotency (consumer_id, idempotency_key)` | `orders` | A double-clicked or retried "Place order" creates exactly one order and one reservation. |
| `seller_orders.offer_id` UNIQUE | `seller_orders` | An offer can become at most one sub-order. |
| `seller_orders.pickup_qr_token` UNIQUE | `seller_orders` | QR tokens cannot collide across orders. |
| `delivery_assignments.suborder_id` UNIQUE | `delivery_assignments` | One delivery job per sub-order. |
| `UNIQUE(assignment_id, agent_id)` | `assignment_rejections` | An agent's rejection is recorded once; rejected jobs are hidden from that agent only. |
| `uq_group_consumer (group_id, consumer_id)` | `group_participants` | A household joins a group once. |
| `UNIQUE(suborder_id, reviewer_id)`, `ck_rating_range (1..5)` | `reviews` | One review per delivered sub-order per reviewer. |
| `uq_price_obs (commodity, market, obs_date)` + `ix_price_series` | `price_observations` | One cleaned observation per series per day; fast history lookup for inference. |
| `UNIQUE(crop_id, name)` | `crop_varieties` | No duplicate varieties. |
| `users.phone`, `users.email`, `agent_profiles.vehicle_reg_no`, `inventory_batches.batch_code`, `orders.order_code`, `group_purchases.code`, `crops.name` UNIQUE | various | Identity and traceability. |
| `ix_farmer_latlng (lat, lng)`, `ix_request_latlng (lat, lng)` | `farmer_profiles`, `demand_requests` | Bounding-box pre-filter for radius search before exact Haversine (PostGIS `ST_DWithin` in production). |
| `ix_batch_crop_status (crop_id, status)` + indexes on `status`, `valid_until`, `expires_at` | batches, offers, requests | Fast browse queries and sweeper scans. |

Any `IntegrityError` raised by these constraints is converted by `backend/app/main.py` into an HTTP 409
"conflicts with existing data" response rather than a server error.
