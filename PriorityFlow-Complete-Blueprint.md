# Task Prioritization & Execution Platform — Complete Blueprint

---

## Project Name
**PriorityFlow** — A Policy-Driven Task Prioritization & Execution Service

## One-Liner (for Resume)
FastAPI service that evaluates incoming tasks against YAML-configured priority rules, routes them through TPS-rate-limited hierarchical executor pools with sliding window throttling, and persists execution history in PostgreSQL. Dockerized with CI/CD.

## Elevator Pitch (for Interviews)
"Imagine Swiggy during peak hours — VIP orders and express deliveries need to be processed before regular ones, but you also can't let the system get overwhelmed. PriorityFlow is a backend service that takes in tasks, evaluates them against configurable business rules, assigns a priority, and executes them through rate-limited executor pools. If the system is at capacity, tasks queue up in priority order rather than just FIFO. All the prioritization rules live in a YAML file, so business logic changes don't require code changes or redeployment."

---

## Tech Stack

| Layer             | Technology          | Why This Choice                                                        |
|-------------------|---------------------|------------------------------------------------------------------------|
| Language          | Python 3.11+        | You already know it. Fast to build. ATS-friendly.                      |
| Web Framework     | FastAPI             | Async-native, auto-generates docs, widely used at Indian startups      |
| Database          | PostgreSQL          | Industry standard. Every SDE-1 JD mentions it.                        |
| DB Access         | SQLAlchemy (async)  | ORM + raw SQL flexibility. Resume keyword.                             |
| Config Format     | YAML                | Human-readable, widely used for infra config                           |
| YAML Parsing      | PyYAML              | Standard Python YAML library                                           |
| Concurrency       | concurrent.futures  | Built-in Python thread pool. No extra dependency.                      |
| Priority Queue    | heapq               | Built-in Python heap. No extra dependency.                             |
| Rate Limiting     | collections.deque   | Built-in. Perfect for sliding window.                                  |
| Testing           | pytest              | Industry standard for Python testing                                   |
| API Testing       | httpx + FastAPI TestClient | Built-in test support, no external server needed              |
| Containerization  | Docker + docker-compose | App + Postgres in one command. ATS keyword.                       |
| CI/CD             | GitHub Actions       | Free, simple, every recruiter knows it                                |
| API Docs          | Auto-generated       | FastAPI gives you Swagger UI for free at /docs                        |

### Python Packages (requirements.txt)

```
fastapi
uvicorn
sqlalchemy[asyncio]
asyncpg
pyyaml
pydantic
pytest
httpx
```

---

## Project Structure

```
priorityflow/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entry point
│   ├── config/
│   │   ├── __init__.py
│   │   ├── loader.py            # YAML config loader + validator
│   │   └── models.py            # Pydantic models for config schema
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── context.py           # TaskContext builder
│   │   ├── condition.py         # Condition evaluator
│   │   ├── priority_tree.py     # Priority tree walker
│   │   └── evaluator.py         # Main engine that ties it all together
│   ├── executor/
│   │   ├── __init__.py
│   │   ├── sliding_window.py    # TPS sliding window counter
│   │   ├── priority_queue.py    # Thread-safe priority queue
│   │   ├── executor.py          # Single executor with TPS gate
│   │   ├── hierarchy.py         # Executor registry + parent-child management
│   │   └── manager.py           # Top-level manager: submit, drain, shutdown
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py            # All 4 API endpoints
│   │   └── schemas.py           # Pydantic request/response models
│   └── db/
│       ├── __init__.py
│       ├── database.py          # Async engine + session setup
│       └── models.py            # SQLAlchemy task history model
├── config/
│   └── priority-config.yaml     # Default priority rules
├── tests/
│   ├── test_condition.py
│   ├── test_priority_tree.py
│   ├── test_sliding_window.py
│   ├── test_priority_queue.py
│   ├── test_executor.py
│   └── test_api.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── README.md
└── .github/
    └── workflows/
        └── ci.yml               # GitHub Actions pipeline
```

---

## Feature Breakdown

---

### FEATURE 1: YAML Configuration System

**What it does:** Loads prioritization rules from a YAML file so business logic changes don't require code changes.

**Sub-features:**

1.1 **Config File Loader**
   - Read YAML file from a given file path
   - Support environment variable override for config path (CONFIG_PATH env var)
   - Parse YAML into Python dictionaries using PyYAML's safe_load

1.2 **Config Schema Validation**
   - Define Pydantic models for each config section
   - Validate that priority-tree is not empty
   - Validate that every leaf node has an executor field
   - Validate that executor parent references actually exist (no dangling parents)
   - Validate no circular parent chains in executors
   - Return clear error messages on validation failure

1.3 **Config Data Model**
   - PoolConfig: top-level with name, version, executors list, priority tree
   - ExecutorSpec: id, parent (optional), tps limit, queue capacity
   - PriorityNode: name, condition string, sort_by (optional), executor (optional), nested_levels (optional)
   - SortSpec: field name, direction (ASC or DESC)

**Sample YAML:**

```yaml
pool:
  name: "order-processing"
  version: "1.0"

  executors:
    - id: "main"
      tps: 1000
      queue_capacity: 5000

    - id: "vip"
      parent: "main"
      tps: 400
      queue_capacity: 2000

    - id: "bulk"
      parent: "main"
      tps: 200
      queue_capacity: 1000

  priority-tree:
    - name: "PLATINUM_CUSTOMERS"
      condition: 'customer_tier == "PLATINUM"'
      sort_by:
        field: priority
        direction: DESC
      executor: "vip"

    - name: "HIGH_VALUE"
      condition: "amount > 100000"
      sort_by:
        field: amount
        direction: DESC
      executor: "vip"

    - name: "DEFAULT"
      condition: "true"
      sort_by:
        field: submitted_at
        direction: ASC
      executor: "bulk"
```

---

### FEATURE 2: Task Context Builder

**What it does:** Takes raw incoming JSON payload + optional metadata and builds a unified context object that the engine can evaluate conditions against.

**Sub-features:**

2.1 **JSON Payload Flattening**
   - Accept a nested JSON dict as input
   - Flatten into dot-notation keys
   - Example: `{"customer": {"tier": "PLATINUM"}}` → `{"customer.tier": "PLATINUM"}`
   - Handle arrays simply (skip deep array flattening — not needed)

2.2 **System Fields Injection**
   - Auto-generate a unique task_id using uuid4
   - Record submitted_at timestamp (epoch milliseconds)
   - Store these as part of the context with a "sys." prefix

2.3 **Metadata Merging**
   - Accept an optional metadata dict (headers, client info, etc.)
   - Store with a "ctx." prefix
   - Example: `{"ctx.client_id": "mobile-app", "ctx.region": "us-east-1"}`

2.4 **Context Object**
   - Single flat dictionary combining req fields, sys fields, and ctx fields
   - Provide a get(key) method that handles dot-notation lookups
   - Return None for missing keys (don't crash)

---

### FEATURE 3: Condition Evaluator

**What it does:** Takes a condition string from the YAML config and a task context, evaluates whether the condition is true or false.

**Sub-features:**

3.1 **Supported Operators**
   - `==`  (equals)
   - `!=`  (not equals)
   - `>`   (greater than)
   - `<`   (less than)
   - `>=`  (greater than or equal)
   - `<=`  (less than or equal)

3.2 **Logical Combinators**
   - `AND` — both sides must be true
   - `OR`  — either side must be true
   - Support only one level: `condition1 AND condition2` or `condition1 OR condition2`
   - No need for nested parentheses or mixed AND/OR (keep it simple)

3.3 **Catch-All**
   - `"true"` as a condition string always returns True
   - Used for the default/fallback node at the bottom of the priority tree

3.4 **Value Resolution**
   - Left side: always a field name, resolved from task context using dot notation
   - Right side: a literal value — string (in quotes), number (int or float), or boolean
   - Type coercion: if comparing a string field to a number, attempt numeric conversion

3.5 **Implementation Approach**
   - Split condition string by `AND` or `OR` first
   - For each sub-condition, use regex or simple string splitting to extract: field, operator, value
   - Look up field from context, compare with value using the operator
   - Return boolean result
   - NO need for a custom tokenizer/lexer/parser — this is the key simplification vs the original

---

### FEATURE 4: Priority Tree Walker

**What it does:** Traverses the priority tree top-to-bottom, evaluates each node's condition, and returns the matched path + target executor.

**Sub-features:**

4.1 **Top-to-Bottom Evaluation**
   - Iterate through priority tree nodes in order
   - For each node, evaluate its condition against the task context
   - First match wins — stop evaluating further nodes at that level

4.2 **Nested Level Support**
   - If a matched node has nested_levels, descend into them
   - Repeat the same top-to-bottom evaluation at the nested level
   - Support 2-3 levels deep (don't need 10 like the original)
   - If no nested match found, the parent node itself is the match

4.3 **Path Vector Generation**
   - As you traverse, record the index (1-based) of the matched node at each level
   - Example: matched 2nd node at level 1, 1st node at level 2 → path vector = [2, 1]
   - This vector is used for priority comparison later

4.4 **Evaluation Result**
   - Return an object/dict containing:
     - path_vector: list of ints (e.g., [1, 2, 1])
     - executor_id: string (e.g., "vip")
     - sort_field: string (e.g., "amount")
     - sort_direction: "ASC" or "DESC"
     - matched_path: human-readable string (e.g., "PLATINUM_CUSTOMERS → HIGH_VALUE")

4.5 **Default Fallback**
   - If no node matches at any level (shouldn't happen if you have a "true" catch-all)
   - Assign to the first executor with lowest priority vector
   - Log a warning

---

### FEATURE 5: Sliding Window TPS Counter

**What it does:** Tracks how many tasks have been processed in the last 1 second to enforce TPS limits.

**Sub-features:**

5.1 **Deque-Based Window**
   - Maintain a collections.deque of timestamps
   - Each timestamp represents one task that was allowed through
   - On every check, first remove all timestamps older than 1 second from the left

5.2 **TPS Check**
   - Method: `allow() -> bool`
   - Clean expired timestamps
   - If current length < TPS limit → add current timestamp, return True
   - If current length >= TPS limit → return False (task should be queued)

5.3 **Thread Safety**
   - Wrap operations in a threading.Lock
   - The lock only needs to cover the clean + check + append operation
   - Keep the critical section small

5.4 **Current Utilization**
   - Method: `current_tps() -> int`
   - Clean expired timestamps, return current deque length
   - Used by the /stats endpoint

---

### FEATURE 6: Priority Queue (Per Executor)

**What it does:** When TPS limit is exceeded, tasks wait in a priority-ordered queue instead of being dropped.

**Sub-features:**

6.1 **Heap-Based Priority Queue**
   - Use Python's heapq module
   - Each entry is a tuple: (path_vector, sort_value, insertion_order, task_data)
   - heapq is a min-heap, so lower path vectors (higher priority) come out first
   - insertion_order (counter) breaks ties for stable ordering

6.2 **Sort Value Handling**
   - If sort direction is ASC → use sort_value as-is (lower = higher priority)
   - If sort direction is DESC → negate the sort_value (for numeric) so heap ordering works
   - For timestamp-based sorting (ASC), earlier submissions come first

6.3 **Capacity Limit**
   - Each queue has a max capacity from config
   - If queue is full when a new task arrives → reject the task (return 429 to caller)

6.4 **Thread-Safe Operations**
   - push(task) — add to heap, check capacity
   - pop() → task — remove highest priority task
   - size() → int — current queue depth
   - is_empty() → bool
   - All wrapped in threading.Lock

---

### FEATURE 7: Executor with TPS Gate

**What it does:** Combines the sliding window and priority queue. Either executes a task immediately or queues it.

**Sub-features:**

7.1 **Single Executor**
   - Has: id, TPS counter (sliding window), priority queue, thread pool reference
   - Has: optional parent executor reference

7.2 **TPS Gate Logic**
   - On task submission:
     - Check own TPS counter → if exceeded, queue the task
     - If self allows, check parent's TPS counter → if parent exceeded, queue the task
     - If both allow → execute immediately
   - This is the hierarchical part — child consumes from parent's budget

7.3 **Immediate Execution**
   - Submit the task's callable/function to a shared ThreadPoolExecutor
   - Record the TPS hit on self AND on parent
   - Update task status to RUNNING

7.4 **Queue Drainer**
   - A background thread per executor
   - Runs in a loop, sleeping briefly (e.g., 10ms) between checks
   - On each cycle: check if TPS has capacity → if yes, pop from priority queue and execute
   - Stops when shutdown is signaled

7.5 **Task State Tracking**
   - Each task has a status: SUBMITTED → QUEUED → RUNNING → COMPLETED / FAILED
   - Store in a thread-safe dict keyed by task_id
   - Update status at each transition with timestamp

---

### FEATURE 8: Executor Manager (Top-Level Coordinator)

**What it does:** Manages all executors, routes tasks to the correct one, handles lifecycle.

**Sub-features:**

8.1 **Executor Registry**
   - On startup, read executor configs and create Executor objects
   - Wire parent-child relationships
   - Create a shared ThreadPoolExecutor (Python's concurrent.futures)
   - Start drainer threads for each executor

8.2 **Task Routing**
   - Accept task context + callable
   - Run through priority engine to get evaluation result
   - Look up target executor by ID from the result
   - Pass task to that executor's TPS gate

8.3 **Graceful Shutdown**
   - Stop accepting new tasks
   - Signal all drainer threads to stop
   - Wait for drainer threads to finish (with timeout)
   - Shutdown the shared thread pool
   - Wait for running tasks to complete (with timeout)

8.4 **Statistics**
   - Track per-executor: submitted count, queued count, executed count, rejected count, current queue depth, current TPS
   - Track overall: total submitted, total completed, total failed
   - Exposed via the /stats endpoint

---

### FEATURE 9: REST API (FastAPI)

**What it does:** Exposes 4 endpoints for task submission, status checks, stats, and config reload.

**Sub-features:**

9.1 **POST /tasks — Submit a Task**
   - Request body:
     ```json
     {
       "payload": {"customer_tier": "PLATINUM", "amount": 250000, "order_id": "ORD-123"},
       "metadata": {"client_id": "mobile-app", "region": "us-east-1"}
     }
     ```
   - Processing:
     - Build TaskContext from payload + metadata
     - Run through priority engine
     - Submit to target executor
     - Save to database
   - Response:
     ```json
     {
       "task_id": "uuid-here",
       "status": "RUNNING" or "QUEUED",
       "priority_path": "PLATINUM_CUSTOMERS",
       "path_vector": [1],
       "executor": "vip",
       "submitted_at": "2025-01-01T00:00:00Z"
     }
     ```
   - Error: 429 if queue is full, 400 if payload is invalid

9.2 **GET /tasks/{task_id} — Check Task Status**
   - Look up task from in-memory state dict + database fallback
   - Response:
     ```json
     {
       "task_id": "uuid-here",
       "status": "COMPLETED",
       "priority_path": "PLATINUM_CUSTOMERS",
       "executor": "vip",
       "submitted_at": "...",
       "started_at": "...",
       "completed_at": "...",
       "error": null
     }
     ```
   - Error: 404 if not found

9.3 **GET /stats — System Statistics**
   - Response:
     ```json
     {
       "executors": {
         "vip": {"current_tps": 150, "tps_limit": 400, "queue_depth": 23, "total_submitted": 5000, "total_completed": 4950, "total_failed": 12, "total_rejected": 5},
         "bulk": {"current_tps": 80, "tps_limit": 200, "queue_depth": 5, "total_submitted": 12000, "total_completed": 11990, "total_failed": 3, "total_rejected": 0}
       },
       "overall": {"total_submitted": 17000, "total_completed": 16940, "total_failed": 15, "active_threads": 12}
     }
     ```

9.4 **PUT /config/reload — Hot-Reload Configuration**
   - Re-read the YAML file from disk
   - Validate the new config
   - If valid: rebuild priority tree, update executor TPS limits
   - If invalid: return 400 with validation errors, keep old config
   - Response: `{"status": "reloaded", "version": "1.1"}` or `{"status": "failed", "errors": [...]}`
   - Note: existing queued tasks keep their old priority — new config applies to new tasks only

---

### FEATURE 10: Database Layer

**What it does:** Persists task execution history in PostgreSQL for durability and querying.

**Sub-features:**

10.1 **Task History Table**
   - Schema:
     ```
     task_history
     ├── task_id         (UUID, primary key)
     ├── payload         (JSONB — the original request payload)
     ├── metadata        (JSONB — context/headers)
     ├── priority_path   (VARCHAR — human-readable matched path)
     ├── path_vector     (VARCHAR — serialized vector like "[1,2]")
     ├── executor_id     (VARCHAR — which executor handled it)
     ├── sort_value      (VARCHAR — the sort-by value)
     ├── status          (VARCHAR — SUBMITTED/QUEUED/RUNNING/COMPLETED/FAILED)
     ├── submitted_at    (TIMESTAMP)
     ├── started_at      (TIMESTAMP, nullable)
     ├── completed_at    (TIMESTAMP, nullable)
     ├── error_message   (TEXT, nullable)
     └── created_at      (TIMESTAMP, auto)
     ```

10.2 **Database Operations**
   - Insert on task submission
   - Update status on each state transition
   - Query by task_id for the GET endpoint
   - Use async operations (asyncpg) so DB calls don't block the API

10.3 **Connection Setup**
   - Database URL from environment variable (DATABASE_URL)
   - Connection pooling via SQLAlchemy async engine
   - Table creation on startup (create_all)

---

### FEATURE 11: Docker + CI/CD

**What it does:** Makes the project runnable in one command and validates code on every push.

**Sub-features:**

11.1 **Dockerfile**
   - Base image: python:3.11-slim
   - Copy requirements.txt, install dependencies
   - Copy app code
   - Expose port 8000
   - CMD: uvicorn app.main:app --host 0.0.0.0 --port 8000

11.2 **docker-compose.yml**
   - Service 1: app (builds from Dockerfile, depends on db, maps port 8000)
   - Service 2: db (postgres:15, environment vars for user/password/db, volume for data persistence)
   - Environment variables passed to app: DATABASE_URL, CONFIG_PATH
   - Health check on postgres before app starts

11.3 **GitHub Actions CI (.github/workflows/ci.yml)**
   - Trigger: push to main, pull requests to main
   - Steps:
     - Checkout code
     - Set up Python 3.11
     - Install dependencies from requirements.txt
     - Run pytest with verbose output
   - No need for Docker build in CI — just run tests

---

### FEATURE 12: Tests

**What it does:** Validates core logic works correctly. 12-15 focused tests.

**Sub-features:**

12.1 **Config Tests (2 tests)**
   - Test valid YAML loads and parses correctly into Pydantic models
   - Test invalid YAML (missing priority tree) raises validation error

12.2 **Condition Evaluator Tests (3 tests)**
   - Test each operator (==, !=, >, <) with simple conditions
   - Test AND/OR combinators
   - Test "true" catch-all returns True regardless of context

12.3 **Priority Tree Tests (2 tests)**
   - Test that first matching node is selected (first-match semantics)
   - Test nested levels produce correct path vector (e.g., [1, 2])

12.4 **Sliding Window Tests (2 tests)**
   - Test that exactly TPS-limit requests are allowed per second
   - Test that after 1 second, window resets and allows new requests

12.5 **Priority Queue Tests (2 tests)**
   - Test that tasks come out in path-vector order (lower vector = higher priority)
   - Test that queue rejects when at capacity

12.6 **API Integration Tests (2-3 tests)**
   - Test POST /tasks returns 200 with correct fields
   - Test GET /tasks/{id} returns task status
   - Test GET /stats returns executor statistics

---

## ATS Keywords Covered

From a single project, your resume now contains:

| Keyword              | Where It Appears                              |
|----------------------|-----------------------------------------------|
| Python               | Entire project                                |
| FastAPI              | API layer                                     |
| REST API             | 4 endpoints                                   |
| PostgreSQL           | Task history storage                          |
| SQLAlchemy           | Database ORM                                  |
| Docker               | Containerization                              |
| docker-compose       | Multi-service setup                           |
| CI/CD                | GitHub Actions                                |
| GitHub Actions       | Automated testing pipeline                    |
| Concurrency          | ThreadPoolExecutor, thread-safe queues        |
| Rate Limiting        | TPS-based sliding window                      |
| Sliding Window       | Core algorithm                                |
| Priority Queue       | Heap-based task ordering                       |
| YAML                 | Configuration management                      |
| Pydantic             | Schema validation                             |
| async                | Async DB operations, FastAPI                  |
| pytest               | Testing framework                             |
| System Design        | Hierarchical executors, backpressure, routing |
| JSONB                | PostgreSQL payload storage                    |
| ORM                  | SQLAlchemy models                             |

---

## Interview Questions You Should Be Ready For

**Q: "Walk me through what happens when a task is submitted."**
A: API receives JSON → TaskContext is built (flatten payload, inject system fields) → Priority engine evaluates conditions top-to-bottom → First match gives us a path vector + target executor → Executor checks TPS via sliding window → If under limit, execute immediately in thread pool → If over limit, task goes into a priority queue ordered by path vector → Background drainer pulls tasks when TPS frees up → Status is tracked through each state and persisted to Postgres.

**Q: "Why sliding window instead of fixed window?"**
A: Fixed window has the boundary burst problem. If your limit is 100 TPS and 99 requests come at second 0.9, then 99 more at second 1.1, you've effectively allowed 198 requests in 0.2 seconds. Sliding window counts from "now minus 1 second" so this can't happen.

**Q: "How does the hierarchical TPS work?"**
A: Child executors consume from their parent's TPS budget. If the VIP executor allows 400 TPS and the parent "main" allows 1000 TPS, every VIP task counts against both counters. So even if VIP hasn't hit its own 400 limit, if main has hit 1000, VIP tasks get queued. This prevents any child from starving others.

**Q: "What happens under heavy load?"**
A: Three layers of backpressure. First, TPS gate stops excess tasks from executing. Second, priority queue absorbs the burst in priority order. Third, if the queue is full, we return 429 to the caller so they can retry. No task is silently dropped.

**Q: "How would you scale this for production?"**
A: Three changes — (1) Replace in-memory priority queue with Redis sorted sets so multiple app instances share state, (2) Add distributed TPS tracking using Redis INCR with TTL, (3) For very high scale, decouple entirely and push to Kafka topics per executor, with consumer groups pulling by priority.

**Q: "Why YAML config instead of database-stored rules?"**
A: For this use case, YAML is simpler and version-controllable via Git. Rules change infrequently. The hot-reload endpoint gives us runtime flexibility without needing a config database. In production, you could extend this to read from a database or config service.

---

## Build Timeline

| Weekend | Day | What You Build                                         |
|---------|-----|--------------------------------------------------------|
| 1       | Sat | Learn concepts (priority queue, sliding window, YAML). Set up repo, folder structure, virtual env. |
| 1       | Sun | Config loader + Task Context builder + Condition evaluator + Priority tree walker + Tests for all |
| 2       | Sat | Sliding window counter + Priority queue + Single executor with TPS gate + Tests |
| 2       | Sun | Executor hierarchy + Manager (routing, draining, shutdown) + Tests |
| 3       | Sat | FastAPI endpoints + Database layer + Wire everything together |
| 3       | Sun | Dockerfile + docker-compose + GitHub Actions + README + API integration tests |

**Total: 6 days of work across 3 weekends.**

---

## README Structure (write this last)

1. **Title + one-liner** — What this project does in one sentence
2. **The Problem** — 3-4 sentences about why task prioritization matters (use the Swiggy analogy)
3. **Architecture Diagram** — Simple text/ASCII showing: API → Engine → Executor → Queue/Execute → DB
4. **Quick Start** — `docker-compose up` and you're running
5. **API Reference** — 4 endpoints with example curl commands and responses
6. **Configuration** — Explain the YAML structure briefly with one example
7. **How It Works** — Brief explanation of priority tree, path vectors, TPS gating
8. **Tech Stack** — Simple table
9. **Running Tests** — `pytest -v`
10. **Future Improvements** — Redis, Kafka, distributed TPS (shows you think ahead)

---

## What NOT to Build (Conscious Cuts)

| Feature from Original Pool         | Why We're Skipping It                                           |
|-------------------------------------|-----------------------------------------------------------------|
| Custom tokenizer/lexer/parser       | Weeks of work. Simple string splitting does the same job.       |
| REGEX, STARTS_WITH, ENDS_WITH, CONTAINS, EXISTS, IS_NULL operators | Overkill. 6 basic operators + AND/OR is enough. |
| 10-level priority tree depth        | 2-3 levels proves the concept identically.                      |
| Unlimited executor nesting          | 1 parent + 2-3 children is enough.                              |
| TIME_BASED, BUCKET_BASED strategies | Original didn't build them either.                              |
| Spring Boot auto-config             | We're using Python/FastAPI.                                     |
| Classpath resource resolution       | Python file paths are simpler.                                  |
| Custom @EnablePool annotation       | Not applicable in Python.                                       |
| Redis caching layer                 | Mention in "Future Improvements" section of README.             |
| JWT authentication                  | Mention in "Future Improvements" section of README.             |
| Swagger/OpenAPI manual setup        | FastAPI gives this for free at /docs.                           |
