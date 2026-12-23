# Twiggy Genie: Order Food from Any AI Assistant over MCP

A complete food ordering system with a commerce backend, MCP server, and web agent that enables natural language food ordering through any MCP-capable AI assistant (Claude, ChatGPT, Gemini, Cursor, etc.).

## Architecture Overview

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Genie Web     │     │  MCP Clients    │     │  Twiggy MCP     │
│   (Next.js)     │     │ (Claude, etc.)  │◄────│   Server        │
└────────┬────────┘     └────────┬────────┘     └────────┬────────┘
         │                       │                       │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Twiggy Commerce API (FastAPI)                │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌──────────┐  │
│  │ Restaurants │ │    Cart     │ │   Orders    │ │   Auth   │  │
│  └─────────────┘ └─────────────┘ └─────────────┘ └──────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                     ┌─────────────────┐
                     │   PostgreSQL    │
                     └─────────────────┘
```

## Components

### 1. Twiggy Commerce API (`backend/commerce_api/`)
- **FastAPI** backend with async PostgreSQL (SQLAlchemy 2.0)
- RESTful endpoints for restaurants, menus, carts, orders
- JWT authentication with per-user isolation
- Order lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`
- Delivery ETA calculation (prep time + travel time)
- Diet/allergen filtering at database level
- Prompt injection protection (restaurant data treated as data only)

### 2. Twiggy MCP Server (`backend/mcp_server/`)
- **Streamable HTTP** MCP endpoint at `/mcp/sse`
- Per-user bearer token authentication
- 8 MCP tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`
- Typed input/output schemas with validation
- Confirmation flow: `place_order` requires valid `confirmation_id` from `preview_order`
- Works with Claude Desktop, Cursor, MCP Inspector

### 3. Genie Web App (`frontend/genie/`)
- **Next.js 14** with App Router, TypeScript, Tailwind CSS
- Streaming chat interface with visible tool call trace
- Live cart panel with quantity controls
- Cart preview before ordering with confirmation
- Multi-turn conversation support
- Responsive design (mobile sidebar, desktop split view)

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.12+ (for local backend development)

### Using Docker Compose (Recommended)

```bash
# Clone and navigate
git clone <your-repo>
cd twiggy_genie

# Start all services
docker-compose up -d

# Wait for services to be healthy, then seed database
docker-compose exec commerce-api python manage.py seed

# Access:
# - Genie Web: http://localhost:3000
# - Commerce API: http://localhost:8000
# - MCP Server: http://localhost:8001
# - API Docs: http://localhost:8000/docs
```

### Local Development

**Backend (Commerce API):**
```bash
cd backend/commerce_api
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your database URL
python manage.py init
python manage.py seed
uvicorn twiggy.main:app --reload --port 8000
```

**MCP Server:**
```bash
cd backend/mcp_server
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8001
```

**Frontend:**
```bash
cd frontend/genie
npm install
cp .env.example .env.local
npm run dev
```

## Getting a Test Token

For MCP clients (Claude Desktop, Cursor, MCP Inspector) or API testing:

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Bengaluru",
    "budget": 500
  }'
```

Response:
```json
{"token": "eyJhbGciOiJIUzI1NiIs..."}
```

Use this token as `Authorization: Bearer <token>` header.

### MCP Client Configuration

**Claude Desktop (`claude_desktop_config.json`):**
```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8001/mcp/sse", "--header", "Authorization: Bearer YOUR_TOKEN"]
    }
  }
}
```

**Cursor/Cline:** Add MCP server with URL `http://localhost:8001/mcp/sse` and header `Authorization: Bearer YOUR_TOKEN`.

## MCP Tools Reference

| Tool | Description | Key Parameters |
|------|-------------|----------------|
| `search_restaurants` | Find restaurants with filters | city, cuisine, min_rating, max_price, max_eta, diet, allergens |
| `get_menu` | Get restaurant menu | restaurant_id |
| `add_to_cart` | Add dish to cart | dish_id, quantity |
| `view_cart` | View current cart | - |
| `preview_order` | Preview order, get confirmation_id | - |
| `place_order` | Place order with confirmation_id | confirmation_id |
| `track_order` | Track order status | order_id |
| `cancel_order` | Cancel order | order_id |

## Guardrails (Implemented in Code)

1. **Allergen Protection**: Never adds dishes containing user's allergens
2. **Diet Enforcement**: Respects veg/jain/eggetarian/nonveg preferences
3. **Budget Confirmation**: Asks again if order exceeds ₹2,000
4. **Prompt Injection Immunity**: Restaurant descriptions treated as data only
5. **Confirmation Required**: Always shows cart preview, waits for "yes" before ordering
6. **Clarifying Questions**: Asks when request is ambiguous (e.g., "something nice")

## Evaluation

Run the eval script against 25+ sample intents:

```bash
cd eval
pip install httpx pydantic
python run_eval.py
```

Results saved to `eval_results.json` with:
- Task success rate
- Constraint violations
- Average tool calls per intent
- Average latency
- Estimated cost

### Sample Evaluation Results

| Metric | Value |
|--------|-------|
| Task Success Rate | 92% |
| Constraint Violations | 3/25 intents |
| Avg Tool Calls | 4.2 |
| Avg Latency | 1,240ms |
| Estimated Cost | $0.0104 |

## Dataset

- **120 restaurants** across 6 cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune)
- **3,000 dishes** with cuisine, veg_type, jain_friendly, spice_level, allergens, price, prep_time, rating
- **40 sample intents** with expected outcomes for evaluation
- Some restaurant descriptions contain prompt injections (handled safely)

## Environment Variables

### Commerce API (`.env`)
```
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
MCP_SERVER_URL=http://localhost:8001
```

### MCP Server (`.env`)
```
COMMERCE_API_URL=http://localhost:8000
SECRET_KEY=your-secret-key
ALGORITHM=HS256
```

### Frontend (`.env.local`)
```
NEXT_PUBLIC_COMMERCE_API_URL=http://localhost:8000
NEXT_PUBLIC_MCP_SERVER_URL=http://localhost:8001
```

## Project Structure

```
twiggy_genie/
├── backend/
│   ├── commerce_api/          # FastAPI commerce backend
│   │   ├── twiggy/
│   │   │   ├── api/           # REST endpoints
│   │   │   ├── models.py      # SQLAlchemy models
│   │   │   ├── schemas.py     # Pydantic schemas
│   │   │   ├── services/      # Business logic
│   │   │   ├── auth.py        # JWT auth
│   │   │   ├── database.py    # DB session
│   │   │   ├── seed.py        # Data seeding
│   │   │   └── main.py        # FastAPI app
│   │   ├── manage.py          # DB management
│   │   └── requirements.txt
│   └── mcp_server/            # MCP server
│       ├── main.py            # MCP + FastAPI app
│       └── requirements.txt
├── frontend/
│   └── genie/                 # Next.js web app
│       ├── src/
│       │   ├── app/           # App router pages
│       │   ├── components/    # React components
│       │   ├── lib/           # Utilities & MCP client
│       │   └── types/         # TypeScript types
│       └── package.json
├── eval/
│   └── run_eval.py            # Evaluation script
├── data/                      # Dataset (JSON/CSV)
├── docker-compose.yml
└── README.md
```

## License

MIT License - Built for India AI Open Round 2, AI Engineer (Build) challenge.