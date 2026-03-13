# PriorityFlow

**A Policy-Driven Task Prioritization & Execution Service**

FastAPI service that evaluates incoming tasks against YAML-configured priority rules, routes them through TPS-rate-limited hierarchical executor pools with sliding window throttling, and persists execution history in PostgreSQL.

---

## The Problem

During peak hours at platforms like Swiggy or Flipkart, all tasks are not equal — VIP orders and express deliveries must be processed before regular ones. But you also can't let the system get overwhelmed. PriorityFlow solves this: it takes in tasks, evaluates them against configurable business rules, assigns a priority, and executes them through rate-limited executor pools. If the system is at capacity, tasks queue up in priority order rather than just FIFO. All prioritization rules live in a YAML file, so business logic changes don't require code changes or redeployment.

---

## Architecture

```
POST /tasks
    │
    ▼
TaskContext Builder  ──── (flatten payload, inject sys fields)
    │
    ▼
Priority Engine      ──── (walk YAML-configured priority tree, first match wins)
    │
    ▼
Executor Manager     ──── (route to target executor by ID)
    │
    ▼
Executor (TPS Gate)  ──── (check own TPS + parent TPS via sliding window)
    ├── Under limit  ──── ThreadPoolExecutor (execute immediately)
    └── Over limit   ──── PriorityQueue (heap, ordered by path vector + sort field)
                              │
                              └── Drainer thread (background, pops when TPS frees up)
    │
    ▼
PostgreSQL           ──── (persist task history: status, timestamps, executor)
```

---

## Quick Start

```bash
docker-compose up
```

The API will be available at `http://localhost:8000`. Swagger docs at `http://localhost:8000/docs`.

---

## API Reference

### POST /tasks — Submit a task

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "payload": {"customer_tier": "PLATINUM", "amount": 250000},
    "metadata": {"client_id": "mobile-app"}
  }'
```

Response:
```json
{
  "task_id": "uuid-here",
  "status": "RUNNING",
  "priority_path": "PLATINUM_CUSTOMERS",
  "path_vector": [1],
  "executor": "vip",
  "submitted_at": "2025-01-01T00:00:00Z"
}
```

### GET /tasks/{task_id} — Check task status

```bash
curl http://localhost:8000/tasks/uuid-here
```

### GET /stats — System statistics

```bash
curl http://localhost:8000/stats
```

Response:
```json
{
  "executors": {
    "vip": {"current_tps": 150, "tps_limit": 400, "queue_depth": 23, ...},
    "bulk": {"current_tps": 80, "tps_limit": 200, "queue_depth": 5, ...}
  },
  "overall": {"total_submitted": 17000, "total_completed": 16940, ...}
}
```

### PUT /config/reload — Hot-reload configuration

```bash
curl -X PUT http://localhost:8000/config/reload
```

---

## Configuration

Edit `config/priority-config.yaml` to define priority rules:

```yaml
pool:
  name: "order-processing"
  version: "1.0"

  executors:
    - id: "main"
      tps: 1000
      queue_capacity: 5000
    - id: "vip"
      parent: "main"   # child consumes from parent's TPS budget
      tps: 400
      queue_capacity: 2000

  priority-tree:
    - name: "PLATINUM_CUSTOMERS"
      condition: 'customer_tier == "PLATINUM"'
      sort_by:
        field: priority
        direction: DESC
      executor: "vip"

    - name: "DEFAULT"
      condition: "true"   # catch-all
      sort_by:
        field: submitted_at
        direction: ASC
      executor: "bulk"
```

Rules are evaluated top-to-bottom; the **first match wins**. A `"true"` condition acts as a catch-all fallback.

---

## How It Works

### Priority Tree & Path Vectors
Each priority tree node has a condition. The engine walks the tree top-to-bottom and returns the first matching node. The node's position (1-based index at each level) becomes the **path vector** — e.g., `[1]` for the first node, `[2, 1]` for the first nested child of the second node. Lower path vectors = higher priority.

### Sliding Window TPS Gating
Each executor tracks its own TPS using a `collections.deque` of timestamps. On every request, timestamps older than 1 second are removed. If `len(window) < tps_limit`, the task executes; otherwise it's queued. This prevents boundary burst problems inherent in fixed windows.

### Hierarchical TPS
Child executors consume from their parent's budget. If VIP executor allows 400 TPS but its parent "main" allows 1000 TPS, every VIP task counts against both counters. This prevents any child from monopolizing the system.

### Three Layers of Backpressure
1. TPS gate stops excess tasks from executing immediately
2. Priority queue absorbs bursts in priority order (heap-based, capacity-limited)
3. If queue is full, caller receives `429 Too Many Requests`

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Framework | FastAPI (async, auto-docs) |
| Database | PostgreSQL + SQLAlchemy (async) |
| Concurrency | ThreadPoolExecutor + heapq + threading.Lock |
| Rate Limiting | Sliding window (collections.deque) |
| Config | YAML (PyYAML) + Pydantic validation |
| Containerization | Docker + docker-compose |
| CI/CD | GitHub Actions |
| Testing | pytest + httpx |

---

## Running Tests

```bash
pip install -r requirements.txt
pytest -v
```

---

## Future Improvements

- **Redis sorted sets** to replace in-memory priority queues for multi-instance deployments
- **Distributed TPS tracking** using Redis INCR with TTL
- **Kafka topics** per executor for ultra-high scale, with consumer groups pulling by priority
- **JWT authentication** for the API endpoints
- **Metrics export** via Prometheus/Grafana
