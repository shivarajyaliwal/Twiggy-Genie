# Twiggy Genie - Architecture Document

## System Overview

Twiggy Genie is a three-component system enabling natural language food ordering via MCP (Model Context Protocol):

1. **Twiggy Commerce API** - Core backend with restaurants, menus, carts, orders
2. **Twiggy MCP Server** - Exposes commerce tools via MCP for AI assistants
3. **Genie Web App** - Twiggy's own web agent using the same MCP tools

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
- **Streamable HTTP** via SSE at `/mcp/sse`
- Message endpoint at `/mcp/messages`
- Compatible with MCP Inspector, Claude Desktop, Cursor

### Authentication
- Bearer token in `Authorization` header
- Token validated via JWT (shared secret with Commerce API)
- User ID extracted from token `sub` claim
- All tool calls executed with user's token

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
- Direct HTTP calls to Commerce API (not MCP server)
- Simpler than SSE for browser context
- Same tool signatures as MCP server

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

## Future Enhancements

- **G1**: Streaming replies with readable tool trace (partially done)
- **G2**: Preference memory from past orders
- **G3**: Live order tracking via SSE/WebSocket
- **Bonus**: Voice ordering, Hinglish, Group orders, Time/weather suggestions