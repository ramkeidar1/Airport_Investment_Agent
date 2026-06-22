# Airport Investment Intelligence Agent

An AI-powered agent that helps investment analysts identify promising airport modernization opportunities. Ask natural language questions about airport congestion, growth, flight mix, and unmet demand — and get scored, explainable answers.

---

## Stack

- **Backend**: FastAPI (Python 3.12)
- **Agent**: LangGraph + LangChain-Anthropic
- **Frontend**: React 19 + TypeScript (Vite 8), react-markdown
- **LLM (intent parsing)**: Claude Haiku 4.5 — `data_parser` node (structured output)
- **LLM (narrative)**: Claude Sonnet 4.6 — `insight_gen` node (streaming)

---

## Project Structure

```
Airport_Investment_Agent/
├── backend/
│   ├── main.py                  # FastAPI app setup, CORS, router registration
│   ├── logger.py                # Shared logger factory
│   ├── routers/
│   │   ├── state.py             # Shared in-memory stores: sessions dict, sse_queue
│   │   ├── sessions.py          # Session CRUD + /state endpoint
│   │   └── chat.py              # POST /chat/{id} and GET /events (SSE)
│   ├── graph/
│   │   ├── state.py             # AgentState TypedDict
│   │   ├── graph.py             # LangGraph graph assembly + coverage-based router
│   │   ├── utils.py             # covered_metrics() helper
│   │   └── nodes/
│   │       ├── data_parser.py   # LLM: extract intent + fetch spec
│   │       ├── aviation.py      # API fetching (no LLM)
│   │       ├── scoring.py       # Deterministic scoring (no LLM)
│   │       ├── insight_gen.py   # LLM: explain scores in natural language
│   │       └── clarify.py       # Fallback when no airports are identified
│   ├── data_sources/
│   │   ├── bts.py               # BTS historical data (Pandas CSV)
│   │   ├── faa.py               # FAA capacity/infrastructure data (static JSON)
│   │   ├── opensky.py           # OpenSky real-time/historical flights (HTTP)
│   │   └── aviationstack.py     # Long-haul ratio (real API + DUMMY_FIELD mock mode)
│   ├── schemas/
│   │   ├── fetch_spec.py        # FetchSpec, DateRange (structured LLM output)
│   │   ├── raw_data.py          # AirportRawData
│   │   └── scores.py            # AirportScore, SubScores, WeightsUsed, WeightedContributions
│   ├── data/
│   │   ├── faa_airports.json
│   │   └── bts_t100.csv
│   ├── requirements.txt
│   └── .env                     # ANTHROPIC_API_KEY, OPENSKY credentials, AVIATIONSTACK_API_KEY
├── frontend/
│   ├── src/
│   │   ├── App.tsx                  # Root: layout, composes useSessions hook
│   │   ├── api/
│   │   │   ├── config.ts            # BASE_URL (VITE_API_URL env var)
│   │   │   ├── chat.ts              # sendMessage(), connectSSE()
│   │   │   ├── sessions.ts          # Session CRUD + fetchSessionState()
│   │   │   └── types.ts             # SSEEvent, Session, AirportScore interfaces
│   │   ├── hooks/
│   │   │   ├── useSessions.ts       # All session state + SSE wiring (useReducer)
│   │   │   └── sessionReducer.ts    # Pure reducer: TOKEN, SCORES, DONE, SESSION_* actions
│   │   └── components/
│   │       ├── SessionSidebar.tsx   # Session list + create/delete/rename
│   │       ├── ChatWindow.tsx       # Message list + input bar
│   │       ├── MessageBubble.tsx    # Individual message rendering (react-markdown)
│   │       ├── Dashboard.tsx        # Right panel: score cards for active session
│   │       ├── ScoreList.tsx        # Ranked list of airport scores
│   │       ├── ScoreCard.tsx        # Per-airport score breakdown
│   │       └── ScoresTable.tsx      # Tabular sub-score view
│   ├── package.json
│   └── vite.config.ts
├── docker-compose.yml
└── ARCHITECTURE.md
```

---

## LangGraph Flow

```
[data_parser] ──→ airports present + metrics missing ──→ [aviation] → [deterministic_scoring] → [insight_gen]
     (LLM)    ↘                                                                                       ↑
               all metrics covered + scores in state ────────────────────────────────────────────────
               no airports → [clarify] → END
```

`data_parser` extracts a `FetchSpec` (airports, metrics, date range) from the conversation. The router then checks data coverage via `covered_metrics()` — if any requested metric is missing from `raw_data` for any airport, it routes to `aviation`; if all data is already in state and scores exist, it routes directly to `insight_gen`.

### Node Responsibilities

| Node | Type | Input | Output |
|------|------|-------|--------|
| `data_parser` | LLM | messages | `fetch_spec`: `{airports, metrics, date_range}` |
| `aviation` | HTTP | `fetch_spec` + existing `raw_data` | `raw_data`: per-airport API responses (merged) |
| `deterministic_scoring` | Python | `raw_data` | `scores`: KPI scores + Investment Score (merged) |
| `insight_gen` | LLM | messages + scores + raw_data | `answer`: natural language explanation |
| `clarify` | Static | — | sets `needs_clarification=True`, asks user for airport codes |

### Routing Logic

The `route_after_parser` function uses `covered_metrics()` to inspect which KPIs are already populated in `raw_data`:

| Condition | Next node |
|---|---|
| No airports extracted | `clarify` |
| Any requested metric missing from existing `raw_data` for any airport | `aviation` → `deterministic_scoring` → `insight_gen` |
| All metrics covered AND scores exist | `insight_gen` (skip data fetch) |
| All metrics covered but no scores yet | `aviation` → `deterministic_scoring` → `insight_gen` |

On follow-up turns that only ask for interpretation ("Why is BOS ranked first?"), all metrics are already covered and `insight_gen` is called directly — no re-fetch. On follow-up turns that request a new airport or a new metric, only the missing data is fetched.

### Graph State

```python
class AgentState(TypedDict):
    messages: list[BaseMessage]                      # full conversation history
    fetch_spec: dict                                 # output of data_parser
    raw_data: dict                                   # output of aviation node (cumulative)
    scores: dict                                     # output of deterministic_scoring (cumulative)
    answer: str                                      # output of insight_gen / clarify
    needs_clarification: bool                        # set by clarify, cleared by data_parser
```

### Multi-session + Conversational Memory

- LangGraph `MemorySaver` checkpointer
- Each chat session gets a `thread_id` (UUID generated on session creation)
- Every graph invocation passes `config = {"configurable": {"thread_id": thread_id}}`
- `messages` in state accumulates full history → `data_parser` resolves follow-up context automatically
- On page load, `useSessions` restores messages and scores from `GET /sessions/{id}/state`

---

## Communication Pattern

A single SSE connection (`GET /events`) serves the entire page. Every streamed event is tagged with `thread_id` so the frontend routes tokens to the correct session. User messages are sent via `POST /chat/{thread_id}` (plain HTTP). Multiple sessions can stream simultaneously — events interleave on the single SSE connection and the frontend separates them by `thread_id`.

```
Frontend                          Backend
   |-- SSE connect /events -------->|  one persistent connection for the whole page
   |-- POST /chat/uuid-123 -------->|  send message (regular HTTP)
   |<-- { thread_id, type:"token",  |  server streams tokens tagged with thread_id
   |      text: "LAX scores..." }   |
   |<-- { thread_id, type:"scores", |  scores payload after graph completes
   |      data: {...} }             |
   |<-- { thread_id, type:"done" }  |  stream complete for that session
```

Flow per message:

1. Frontend sends `POST /chat/{thread_id}` with the user message
2. Backend invokes the LangGraph graph via `graph.astream_events`, captures `on_chat_model_stream` events from `insight_gen`
3. Tokens are enqueued to the global `sse_queue` tagged with `thread_id`
4. After the graph finishes, scores (if any) and a `done` event are enqueued
5. The SSE `/events` stream delivers all events to all connected clients; the frontend filters by `thread_id`

---

## FastAPI Endpoints

```
POST   /sessions                       # create new session → returns thread_id
GET    /sessions                       # list all active sessions
DELETE /sessions/{thread_id}           # remove session from memory
POST   /chat/{thread_id}               # send a user message, run graph
GET    /events                         # SSE stream — all sessions multiplexed by thread_id
GET    /sessions/{thread_id}/state     # full LangGraph state snapshot (messages, scores, raw_data)
```

---

## Data APIs

### OpenSky Network (free, OAuth2 credentials needed)
- **Endpoint**: `GET /api/flights/departure?airport={ICAO}&begin={ts}&end={ts}`
- **Use**: Daily departure counts → capacity utilization proxy
- **Fallback**: Returns `None` on failure; node marks `missing_sources = ["opensky"]`

### AviationStack
- **Use**: Long-haul ratio per airport
- **Primary heuristic**: Wide-body aircraft type detection (A330/A350/B777/B787/etc.)
- **Fallback heuristic**: Timezone-based cross-region routing proxy
- **Mock mode**: Set `DUMMY_FIELD=true` → returns 0.25 for all airports (no API key needed)
- **No API key**: Returns `None`; `aviationstack` added to `missing_sources`

### BTS (Bureau of Transportation Statistics)
- **Access**: Pre-downloaded CSV (`data/bts_t100.csv`, T-100 Domestic Segment)
- **Use**: Annual passenger counts, YoY growth, flights operated, average delay
- **Strategy**: Loaded into pandas DataFrame at startup, queried in memory via `asyncio.to_thread`

### FAA Airport Data
- **Access**: Static JSON (`data/faa_airports.json`)
- **Use**: IATA→ICAO mapping, declared hourly capacity
- **Strategy**: Bundled static file, O(1) dict lookup by IATA code

---

## Deterministic Scoring Methodology

### Airport Expansion Opportunity Score (0–100)

A composite score that quantifies how strongly an airport's operational data supports the investment case for physical expansion or modernization.

```
Score = 0.30 × Utilization + 0.25 × Growth + 0.25 × Delay + 0.20 × LongHaul
```

| KPI | Weight | Formula | Source | Investment Rationale |
|-----|--------|---------|--------|----------------------|
| **Capacity Utilization** | 30% | `(daily_departures / (declared_hourly_cap × 9)) × 100`, capped at 100 | BTS flights/365 (fallback: OpenSky) + FAA | An airport at or near declared capacity has a captive, demonstrated market. Expansion adds monetizable throughput where demand already exists. |
| **Growth Trajectory** | 25% | `((pax_current / pax_prior) - 1) × 100 / 10`, normalized 0–100 (10% YoY → score of 100) | BTS | Rising passenger volume de-risks the investment by confirming that expanded capacity will be absorbed. |
| **Delay Index** | 25% | `(avg_delay_min / 60) × 100`, inverted (higher delay = higher score) | BTS | Chronic delays signal infrastructure bottlenecks — capital investment has a clear operational problem to solve. |
| **Long-haul Mix** | 20% | `long_haul_ratio × 100` | AviationStack | Long-haul operations generate higher landing fees and premium terminal spend per flight. |

Each sub-score is normalized to 0–100 before weighting. The `display_score` is `total / 10` on a 0–10 scale.

**Weight redistribution** — any skipped sub-score (missing source) is excluded and remaining weights are scaled proportionally. A score computed from fewer than 4 KPIs is marked `partial: true`.

---

## React Frontend

Three-column layout — multiple sessions live on the **same page** simultaneously:

```
┌─────────────────┬────────────────────────────────────┬──────────────────┐
│  Sessions       │  Chat Window                       │  Dashboard       │
│  ─────────────  │  ─────────────────────────────────  │  ──────────────  │
│  ● Session 1    │  [user] Which NE airports...       │  BOS  8.2 / 10   │
│  ● Session 2    │  [agent] BOS scores 82/100...      │  JFK  7.1 / 10   │
│  + New Chat     │  [user] Why is BOS ranked first?   │  EWR  6.8 / 10   │
│                 │  [agent] streaming...              │                  │
│                 │  ─────────────────────────────────  │                  │
│                 │  [ Type a message...          Send ]│                  │
└─────────────────┴────────────────────────────────────┴──────────────────┘
```

- **`useSessions` hook**: All state management via `useReducer`. Dispatches `TOKEN`, `SCORES`, `DONE`, and `SESSION_*` actions. Restores existing sessions from the backend on mount.
- **Session Sidebar**: Lists all active sessions. Clicking switches the chat panel. "New Chat" calls `POST /sessions`.
- **Chat Window**: Displays the selected session's message history with streaming output via SSE.
- **Dashboard**: Shows `ScoreCard` components for all airports scored in the active session, updated via SSE `scores` events.
- No auth required — sessions are ephemeral in-memory.

---

## Running Locally

```bash
# Backend (runs on http://localhost:8742)
cd backend
pip install -r requirements.txt
# Edit .env and add ANTHROPIC_API_KEY (and optionally OPENSKY credentials)
uvicorn main:app --reload --port 8742

# Frontend (runs on http://localhost:5173)
cd frontend
npm install
npm run dev
```

### Docker

```bash
docker compose up --build
```

Backend on `http://localhost:8742`, frontend on `http://localhost:4742`.

---

## Verification

1. Ask: *"Which airports in New England are candidates for expansion?"* → expect a scored, ranked list with Dashboard scores updated
2. Follow up: *"Why is BOS ranked first?"* → expect a contextual answer referencing prior scores (no re-fetch)
3. Open two browser tabs → verify sessions are fully isolated
4. Send a non-aviation message → verify the clarify node responds asking for airport codes
5. Simulate OpenSky failure by removing credentials → verify partial score with uncertainty flag is still returned
