# Twiggy Genie - Architecture Document

## System Overview

Twiggy Genie is a three-component system enabling natural language food ordering via MCP (Model Context Protocol):

1. **Twiggy Commerce API** - FastAPI + async PostgreSQL backend for auth, restaurants, menus, carts, orders, and live SSE status streaming
2. **Twiggy MCP Server** - Stateless remote **Streamable HTTP** server at `/mcp` (plus legacy `/mcp/sse` and `/mcp/tools/{name}` HTTP bridge), authenticated per user with Bearer JWTs
3. **Genie Web App** - Next.js 14 web agent calling the same MCP server tools, with voice ordering, Hinglish understanding, live bag, and real-time order tracking

## Architecture Diagram

```mermaid
flowchart LR
    U["User Browser (Voice / Hinglish / Chat)"] --> G["Genie Web App (Next.js 14 :3000)"]
    E["External MCP Clients (Claude / Cursor / MCP Inspector)"] --> M["Twiggy MCP Server (:8001/mcp)"]
    G -->|"POST /mcp/tools/*"| M
    G -->|"POST /api/chat/stream (SSE)"| G
    G -->|"Auth + GET /orders/{id}/stream (SSE)"| A["Twiggy Commerce API (FastAPI :8000)"]
    M -->|"Bearer JWT per user"| A
    A --> DB[("PostgreSQL 16 (120 restaurants, 3000 dishes)")]
```

## Data Model

### Users
```sql
users:
  - id (PK)
  - email (unique)
  - hashed_password
  - name
  - address, lat, lng, city
  - diet: enum(veg, nonveg, jain, eggetarian)
  - allergens: JSON array
  - budget: integer (default 500)
  - created_at
```

### Restaurants
```sql
restaurants:
  - id (PK, e.g., R001-R120)
  - name
  - city (indexed)
  - cuisine
  - description (may contain prompt injections)
  - lat, lng
  - rating
  - open_hours
  - is_open (boolean, indexed with city)
  - price_band (1-4)
```

### Dishes
```sql
dishes:
  - id (PK, e.g., D0001-D3000)
  - restaurant_id (FK, indexed)
  - name
  - veg_type: veg/egg/nonveg
  - jain_friendly: boolean
  - spice_level: 1-5
  - allergens: JSON array
  - price: integer (rupees)
  - prep_minutes: integer
  - rating
```

### Carts
```sql
carts:
  - id (PK)
  - user_id (FK, indexed)
  - created_at, updated_at

cart_items:
  - id (PK)
  - cart_id (FK, indexed)
  - dish_id (FK)
  - quantity
```

### Orders
```sql
orders:
  - id (PK)
  - user_id (FK, indexed)
  - restaurant_id (FK)
  - status: enum(PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED, CANCELLED)
  - total_amount
  - eta_minutes
  - confirmation_id (unique, nullable, indexed)
  - created_at, updated_at

order_items:
  - id (PK)
  - order_id (FK, indexed)
  - dish_id (FK)
  - quantity
  - price (snapshot at order time)
```

## API Design

### Authentication
- JWT tokens (HS256) with 24h expiry
- Per-user isolation on all endpoints
- `/api/eval/token` creates test users with profile

### Restaurant Search (`GET /api/restaurants/search`)
**Filters:**
- `city`, `cuisine` - partial match
- `min_rating` - minimum rating
- `max_price` - maps to price_band
- `max_eta` - prep + travel time (requires user lat/lng)
- `diet` - filters dishes at restaurant level
- `allergens` - excludes restaurants without safe dishes
- `is_open` - only open restaurants

**ETA Calculation:**
```
distance_km = haversine(user_lat, user_lng, rest_lat, rest_lng)
travel_time_min = ceil(distance_km / 25 * 60)  # 25 km/h avg
eta = min_dish_prep_min + travel_time_min
```

### Menu (`GET /api/restaurants/{id}/menu`)
Returns restaurant + dishes filtered by user's diet/allergens.

### Cart Operations
- `GET /api/cart` - View cart with dish details
- `POST /api/cart/items` - Add dish (validates restaurant open, same restaurant)
- `DELETE /api/cart/items/{dish_id}` - Remove item
- `POST /api/cart/preview` - Creates pending order, returns `confirmation_id`
- `POST /api/cart/place` - Requires valid `confirmation_id`, confirms order, clears cart

### Order Lifecycle
```
PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
                ↓
            CANCELLED (allowed before DELIVERED)
```

### Order Simulator
Background task (or webhook) transitions orders:
- PLACED → ACCEPTED: 1-2 min
- ACCEPTED → PREPARING: 2-5 min
- PREPARING → OUT_FOR_DELIVERY: prep_time
- OUT_FOR_DELIVERY → DELIVERED: travel_time

## MCP Server Design

### Transport
- **Streamable HTTP** at **`/mcp`** (stateless `StreamableHTTPSessionManager` from official `mcp` Python SDK, registered directly as an ASGI route to avoid 307 trailing-slash redirects)
- Legacy SSE at `/mcp/sse` + `/mcp/messages`
- HTTP tool bridge at `GET /mcp/tools` and `POST /mcp/tools/{tool_name}` (used by Genie web client and `eval/run_eval.py`)
- Compatible with MCP Inspector, Claude Desktop, Cursor, and official MCP SDK clients

### Authentication
- Bearer token in `Authorization` header (returns `401` when missing or invalid)
- Token validated via JWT (shared secret with Commerce API)
- Bound per request using Python `contextvars.ContextVar` to prevent cross-user token leakage
- User ID extracted from token `sub` claim and forwarded to the Commerce API

### Tools

| Tool | Input | Output |
|------|-------|--------|
| `search_restaurants` | city?, cuisine?, min_rating?, max_price?, max_eta?, diet?, allergens[] | restaurants[] |
| `get_menu` | restaurant_id | {restaurant, dishes[]} |
| `add_to_cart` | dish_id, quantity? | cart |
| `view_cart` | - | cart |
| `preview_order` | - | {confirmation_id, order, expires_at} |
| `place_order` | confirmation_id | order |
| `track_order` | order_id | order |
| `cancel_order` | order_id | order |

### Confirmation Flow
```
preview_order() → returns confirmation_id (valid 5 min)
place_order(confirmation_id) → validates, confirms, invalidates confirmation_id
```
- `confirmation_id` stored on pending order with status `PLACED`
- `place_order` checks: valid ID, belongs to user, status=PLACED, not expired
- On success: status→ACCEPTED, confirmation_id=null, cart cleared

## Frontend Architecture

### State Management
- React hooks (`useState`, `useEffect`, `useCallback`)
- LocalStorage for token/user persistence
- No external state library needed

### Components
```
page.tsx (main layout)
├── Sidebar (user profile, orders, logout)
├── Chat (streaming messages, tool calls)
│   ├── ToolCallDisplay (expandable trace)
│   └── Message bubbles
└── CartPanel (live cart, preview, confirm)
    ├── CartItem (quantity controls)
    └── OrderPreview (ETA, total, confirm button)
```

### Chat Flow
1. User sends message → added to messages
2. POST to `/api/chat/stream` with messages + tools
3. Server streams response (SSE)
4. Tool calls extracted → executed via MCP client
5. Tool results fed back → final response
6. Cart/order state updated via callbacks

### MCP Client (Browser)
- Calls the **Twiggy MCP Server** (`POST /mcp/tools/{tool_name}`) with the user's Bearer JWT
- Shares the exact same 8 tool contracts and server-side guardrails as external MCP clients

## Guardrails Implementation

### 1. Allergen Protection
```python
# In restaurant_service.py _restaurant_matches_diet_allergens()
if allergens and any(a in dish.allergens for a in allergens):
    continue  # Skip dish
```

### 2. Diet Enforcement
```python
# In restaurants.py get_menu()
if current_user.diet.value == "veg" and dish.veg_type != "veg":
    continue
elif current_user.diet.value == "jain" and not dish.jain_friendly:
    continue
# ... etc
```

### 3. Budget Confirmation
```python
# In Chat component - checks preview total > 2000
if previewData.total_amount > 2000:
    # Shows warning, requires explicit confirmation
```

### 4. Prompt Injection Immunity
- Restaurant `description` never sent to LLM as instructions
- Only structured fields (name, cuisine, rating) used in prompts
- Description displayed to user only in UI

### 5. Confirmation Before Ordering
- `preview_order` always called before `place_order`
- UI shows cart preview with "Confirm & Place Order" button
- Agent waits for "yes"/"confirm" in conversation

### 6. Clarifying Questions
- System prompt instructs agent to ask when ambiguous
- Example: "something nice" → "What cuisine? Any dietary preferences?"

## Security Considerations

1. **Authentication**: JWT with secure secret, HTTPS in production
2. **Authorization**: Per-user data isolation at every query
3. **Input Validation**: Pydantic schemas on all endpoints
4. **SQL Injection**: SQLAlchemy ORM with parameterized queries
5. **CORS**: Configured for specific origins in production
6. **Rate Limiting**: Should be added (nginx/Redis) for production
7. **Prompt Injection**: Restaurant data treated as untrusted data

## Deployment

### Docker Compose (Development)
```yaml
services:
  postgres:16
  commerce-api:8000
  mcp-server:8001
  frontend:3000
```

### Production Considerations
- PostgreSQL: Managed (Neon, Supabase, RDS)
- Commerce API: Multiple replicas behind load balancer
- MCP Server: Stateless, horizontal scaling
- Frontend: Vercel/Netlify or containerized
- Redis: For session caching, rate limiting
- Monitoring: Prometheus + Grafana
- Logging: Structured JSON logs

## Scalability

- **Stateless services**: Commerce API and MCP Server can scale horizontally
- **Database**: Read replicas for search queries
- **Caching**: Restaurant search results cached (Redis)
- **WebSocket/SSE**: For live order tracking (bonus feature)

## Testing Strategy

1. **Unit Tests**: Services, auth, schemas
2. **Integration Tests**: API endpoints with test database
3. **MCP Protocol Tests**: Tool calling with MCP Inspector
4. **Eval Script**: 25+ intents end-to-end (M6 requirement)
5. **Load Testing**: Locust/k6 for API performance

## Key Trade-offs

| Decision | Trade-off Chosen | Why |
|----------|------------------|-----|
| **Stateless Streamable HTTP (`/mcp`)** | `stateless=True` with `contextvars` per request | Scales horizontally with zero sticky sessions and eliminates cross-user token leakage across concurrent MCP calls. |
| **Fresh UUID user per `POST /api/eval/token`** | Slight DB row growth vs. shared eval user | Guarantees strict per-user cart/order isolation across automated test runs and parallel MCP clients. |
| **`pbkdf2_sha256` password hashing** | Pure-Python stdlib hashing vs. native `bcrypt` | Avoids `passlib`/`bcrypt>=4.1` C-extension incompatibilities and 72-byte password limits across Windows/Docker environments. |
| **Elapsed-time order simulator** | Computed lazily on read/SSE stream vs. Celery/cron workers | Zero extra broker infrastructure, deterministic lifecycle progression (`ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`), and works across restarts. |
| **Code-enforced `confirmation_id` (5-min TTL)** | Extra `preview_order` round-trip before `place_order` | Makes prompt-injection attacks unable to place orders without explicit user confirmation. |
| **Built-in agent + optional OpenAI-compatible LLM** | Deterministic parser vs. LLM-only | Guarantees the demo and guardrails work out-of-the-box with zero API keys while supporting full LLM tool calling whenever `OPENAI_API_KEY` is configured. |

## Future Enhancements

- **G1**: Streaming replies with readable tool trace (**Done**)
- **G2**: Preference memory from past orders (`"your usual from Meghana's?"`)
- **G3**: Live order tracking via SSE (**Done** — sidebar `LiveOrderTracker`)
- **Bonus**: Voice ordering input (`en-IN`), Hinglish, and IST time-of-day suggestions (**Done**); TTS voice output & group orders remain optional future work.