# Architecture — Airport Investment Agent

## Overview

A full-stack AI assistant that evaluates airport investment opportunities. Users describe airports in natural language; the system fetches live and static aviation data, computes deterministic KPI scores, and streams an LLM-generated analysis back to the browser.

```
Browser (React + Vite)
        │  REST + SSE
        ▼
FastAPI  (main.py + routers/)
        │
        ▼
LangGraph pipeline  ──►  Data APIs  ──►  Scoring engine  ──►  Claude (insight_gen)
```

---

## Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 8 |
| Backend | FastAPI, Python 3.12, Uvicorn |
| Agent orchestration | LangGraph 0.2, LangChain-Anthropic |
| LLM — intent parser | Claude Haiku 4.5 (structured output via `data_parser`) |
| LLM — narrative | Claude Sonnet 4.6 (streaming via `insight_gen`) |
| State persistence | LangGraph `MemorySaver` (in-process, keyed by `thread_id`) |
| Session store | In-memory dict in `routers/state.py` |
| Data sources | BTS T-100 CSV, FAA JSON, OpenSky API, AviationStack API |

---

## Repository Layout

```
Airport_Investment_Agent/
├── backend/
│   ├── main.py               # FastAPI app setup, CORS, router registration
│   ├── logger.py             # Shared logger factory
│   ├── requirements.txt
│   ├── .env                  # ANTHROPIC_API_KEY, OPENSKY_CREDENTIALS, AVIATIONSTACK_API_KEY
│   ├── routers/
│   │   ├── state.py          # Shared in-memory stores: sessions dict, sse_queue
│   │   ├── sessions.py       # POST/GET/DELETE /sessions, GET /sessions/{id}/state
│   │   └── chat.py           # POST /chat/{id}, GET /events (SSE)
│   ├── data_sources/
│   │   ├── faa.py            # Static JSON lookup (declared hourly cap, ICAO code)
│   │   ├── bts.py            # Pandas query over BTS T-100 CSV
│   │   ├── opensky.py        # OAuth2 + async HTTP (24-hour departure count)
│   │   └── aviationstack.py  # Long-haul ratio via wide-body detection + timezone proxy;
│   │                         #   DUMMY_FIELD=true → fixed 0.25 mock;
│   │                         #   no API key → returns None
│   ├── data/
│   │   ├── faa_airports.json
│   │   └── bts_t100.csv
│   ├── schemas/
│   │   ├── fetch_spec.py     # FetchSpec, DateRange (structured LLM output contract)
│   │   ├── raw_data.py       # AirportRawData
│   │   └── scores.py         # AirportScore, SubScores, WeightsUsed, WeightedContributions
│   └── graph/
│       ├── state.py          # AgentState (TypedDict)
│       ├── graph.py          # LangGraph builder + conditional router
│       ├── utils.py          # covered_metrics() helper
│       └── nodes/
│           ├── data_parser.py   # Claude → FetchSpec (structured output)
│           ├── aviation.py      # Parallel async data fetch
│           ├── scoring.py       # Deterministic KPI scoring
│           ├── insight_gen.py   # Claude → streaming narrative
│           └── clarify.py       # Fallback when no airports are identified
└── frontend/
    ├── src/
    │   ├── App.tsx               # Root layout, composes useSessions hook
    │   ├── api/
    │   │   ├── config.ts         # BASE_URL (VITE_API_URL env var, default localhost:8742)
    │   │   ├── chat.ts           # sendMessage(), connectSSE() factory
    │   │   ├── sessions.ts       # createSession(), listSessions(), deleteSession(),
    │   │   │                     #   fetchSessionState()
    │   │   └── types.ts          # SSEEvent, Session, AirportScore, SubScores interfaces
    │   ├── hooks/
    │   │   ├── useSessions.ts    # All session state + SSE wiring (useReducer)
    │   │   └── sessionReducer.ts # Pure reducer: TOKEN, SCORES, DONE, SESSION_* actions
    │   └── components/
    │       ├── SessionSidebar.tsx
    │       ├── ChatWindow.tsx
    │       ├── MessageBubble.tsx
    │       ├── Dashboard.tsx     # Right panel: scores for active session
    │       ├── ScoreList.tsx
    │       ├── ScoreCard.tsx
    │       └── ScoresTable.tsx
    └── package.json
```

---

## LangGraph Pipeline

### State (`AgentState`)

| Field | Type | Description |
|---|---|---|
| `messages` | `list[BaseMessage]` | Full conversation history (append-only via `add_messages`) |
| `fetch_spec` | `dict` | Airports, metrics, date range extracted from the query |
| `raw_data` | `dict[IATA → AirportRawData]` | Raw numbers from data sources |
| `scores` | `dict[IATA → AirportScore]` | Computed KPI scores |
| `answer` | `str` | Final LLM narrative |
| `needs_clarification` | `bool` | Set by `clarify`, cleared by `data_parser` |

### Node Flow

```
                  ┌──────────────┐
      message ──► │  data_parser │ (Claude structured output → FetchSpec)
                  └──────┬───────┘
                         │
           ┌─────────────┼─────────────┐
           ▼             ▼             ▼
        clarify      aviation      insight_gen  ◄── (all metrics covered + scores in state)
           │         (async)           │
           │             │             │
           │      deterministic_       │
           │         scoring           │
           │             │             │
           └─────────────┴────────────►END
```

**Routing logic** (`route_after_parser` in `graph.py`):

The router uses `covered_metrics()` — a utility that inspects which KPIs are already present in `raw_data`:

| Condition | Next node |
|---|---|
| No airports extracted | `clarify` |
| Any requested metric missing from existing `raw_data` for any airport | `aviation` → `deterministic_scoring` → `insight_gen` |
| All metrics covered in state AND scores exist | `insight_gen` (skip data fetch) |
| All metrics covered but no scores yet | `aviation` → `deterministic_scoring` → `insight_gen` |

`covered_metrics(airport_data)` returns the set of KPIs that can be computed from a given airport's raw data dict (based on which fields are non-None).

### Nodes

**`data_parser`** — Uses Claude Haiku with `.with_structured_output(FetchSpec)` to parse the full conversation history into IATA codes, a date range, and requested metrics. Strips any non-`[A-Z]{3}` codes before returning. The system prompt instructs Claude to expand geographic region names (e.g. "Northeast", "Southeast") into their constituent major IATA codes. If `needs_clarification` was set by the previous turn, the node re-evaluates the full conversation to determine the correct airports and metrics.

**`aviation`** — Fetches all airports in parallel with `asyncio.gather`. For each airport, only the metrics not already covered in existing state are re-fetched. The four data sources are called in two sequential stages to respect a data dependency (`icao` from FAA is required before OpenSky can be called):

1. FAA (inline sync — O(1) dict lookup), then BTS (`asyncio.to_thread` — Pandas CSV filter, offloaded to thread pool so the event loop stays free)
2. OpenSky + AviationStack concurrently via `asyncio.gather` (both async HTTP)

The node merges newly fetched fields over any existing raw data for each airport. Partial failures are recorded in `missing_sources`; the node never raises.

**`deterministic_scoring`** — Pure function, no LLM. Computes four sub-scores (0–100 each), redistributes weights proportionally when sources are missing, and produces a `display_score` on a 0–10 scale. Merges new scores over existing ones in state.

| KPI | Formula | Notes |
|---|---|---|
| Utilization | `(daily_departures / (hourly_cap × 9)) × 100` | Prefers BTS `flights_current / 365`; falls back to OpenSky `daily_ops` |
| Growth | `((pax_current / pax_prior) − 1) × 100 / 10` | 10% YoY → score of 100; capped at 100 |
| Delay | `(avg_delay_min / 60) × 100` | Higher delay = higher score (more opportunity) |
| Long-haul | `long_haul_ratio × 100` | Ratio already 0–1 from AviationStack |

Base weights: utilization 30%, growth 25%, delay 25%, long-haul 20%.

**`insight_gen`** — Streams Claude Sonnet 4.6 output. Receives scores + raw data injected into the system prompt alongside conversation history. The backend captures `on_chat_model_stream` events only from this node (via `graph.astream_events`) and forwards tokens to the SSE queue.

**`clarify`** — Sets `needs_clarification = True`, adds a fixed AIMessage asking for airport codes, and ends the turn. `data_parser` reads this flag on the next turn to re-evaluate the full conversation.

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/sessions` | Create session, return `thread_id` |
| `GET` | `/sessions` | List all live sessions |
| `DELETE` | `/sessions/{thread_id}` | Remove session from memory |
| `POST` | `/chat/{thread_id}` | Run graph, enqueue SSE events, return `{status: "ok"}` |
| `GET` | `/events` | Global SSE stream (all sessions share one queue) |
| `GET` | `/sessions/{thread_id}/state` | Full LangGraph state snapshot (includes messages, scores, raw_data) |

---

## Real-time Delivery (SSE)

All sessions share a single `asyncio.Queue` (`sse_queue` in `routers/state.py`). The `/events` endpoint streams every item to every connected client; the frontend filters by `thread_id`.

Event types:

| Type | Payload | When |
|---|---|---|
| `token` | `text: string` | Each streaming chunk from `insight_gen` (or word-by-word from `clarify`) |
| `scores` | `data: Record<IATA, AirportScore>` | After graph completes, whenever scores are present in state |
| `done` | — | Graph run finished |

---

## Frontend Architecture

`useSessions` hook (in `hooks/useSessions.ts`) owns all state via `useReducer`:

- `sessions: Map<thread_id, {name, messages, scores, sending}>` — single source of truth
- `sending: boolean` per session — set by `MESSAGE_SENT` action, cleared by `DONE`
- One SSE connection opened on mount via `connectSSE()`, cleaned up on unmount

`App.tsx` consumes the hook and composes the three-column layout:

```
┌─────────────────┬────────────────────────────┬──────────────────┐
│  SessionSidebar │       ChatWindow            │    Dashboard     │
│  (session list) │  (messages + input bar)     │  (score cards)   │
└─────────────────┴────────────────────────────┴──────────────────┘
```

On startup, `useSessions` calls `listSessions()` then `fetchSessionState()` for each session to restore messages and scores from the LangGraph `MemorySaver` checkpoint.

`api/chat.ts` provides `sendMessage()` and the `connectSSE()` factory that returns a cleanup function.  
`api/sessions.ts` provides session CRUD and `fetchSessionState()` which maps the `/state` response into frontend types.

---

## Data Sources

| Source | Type | What it provides |
|---|---|---|
| `data/faa_airports.json` | Static file | ICAO code, declared hourly capacity |
| `data/bts_t100.csv` | Static file | Annual passengers, flights, average delay by year |
| OpenSky Network API | Live HTTP | Departure count in the last 24 hours (requires OAuth2 credentials) |
| AviationStack API | Live HTTP | Long-haul ratio via wide-body aircraft type detection (primary) or timezone-based cross-region proxy (fallback). Set `DUMMY_FIELD=true` for a fixed 0.25 mock. Returns `None` when no API key is configured. |

---

## Key Design Decisions

**Deterministic scoring before LLM** — The scoring node runs before `insight_gen` so the LLM receives pre-computed, auditable numbers rather than deriving them itself. This makes scores reproducible and prevents hallucinated metrics.

**Coverage-based routing** — The router uses `covered_metrics()` to inspect which KPIs are already populated in `raw_data` for each requested airport. Follow-up questions that don't request new airports or new metrics skip straight to `insight_gen` without a re-fetch; follow-ups that request a new metric or new airport trigger a targeted partial fetch.

**`MemorySaver` checkpointer** — LangGraph persists full conversation state across turns in-process. This enables the data-coverage shortcut: if `raw_data` already contains all requested metrics, the graph jumps directly to `insight_gen`.

**Global SSE queue** — A single queue simplifies the server but means every connected browser tab receives all sessions' events. The frontend discards events whose `thread_id` does not match the active session.

**Partial data tolerance** — Every data source is treated as optional. `AirportRawData.partial` and `missing_sources` propagate through scoring and into the LLM prompt so analysts see exactly what data backed each score.

**Data normalization contract** — `aviation` normalizes all four API responses into `AirportRawData` before passing to scoring. `deterministic_scoring` never sees raw API formats — it only reads named fields:

```python
{
    "daily_ops": int | None,            # OpenSky — 24h departure count
    "declared_hourly_cap": int | None,  # FAA — declared hourly capacity
    "pax_current": int | None,          # BTS — current year passengers
    "pax_prior": int | None,            # BTS — prior year passengers
    "avg_delay_min": float | None,      # BTS — average delay in minutes
    "flights_current": int | None,      # BTS — flights operated (used for utilization)
    "long_haul_ratio": float | None,    # AviationStack — fraction of flights > 1500mi
    "partial": bool,                    # True if any source failed
    "missing_sources": list[str],       # e.g. ["aviationstack"]
    "error": str | None,                # Set if the entire airport fetch raised an exception
}
```

Any field that could not be fetched is set to `None` — never omitted, never a placeholder string.
