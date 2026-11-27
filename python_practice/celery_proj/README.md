# Celery + FastAPI Learning Notes

A practice project demonstrating background task processing with **FastAPI**, **Celery**, and **Redis**.

---

## 1. How Celery Works

Instead of running slow work inside an HTTP request, FastAPI sends a task message to a **Broker** (Redis), and separate **Worker** processes pick it up and execute it in the background.

```text
Client ──POST /upload──▶ FastAPI (Producer) ──.delay()──▶ Redis Broker (DB 0)
                           │                                     │
                     returns task_id                      Worker pulls task
                                                                 │
                                                          runs Python task
                                                                 │
                                                          saves result ──▶ Redis Backend (DB 1)
```

### Key Components
- **Producer (`app/main.py`)**: Calls `task.delay(...)` to enqueue a task message and immediately returns a `task_id`.
- **Broker (`redis://localhost:6379/0`)**: Holds queued task messages. If workers are down, tasks wait safely in Redis until a worker starts.
- **Worker (`app/tasks.py`)**: Separate process(es) that pull messages from the broker and run the `@celery_app.task` functions.
- **Result Backend (`redis://localhost:6379/1`)**: Stores task states (`PENDING`, `STARTED`, `RETRY`, `SUCCESS`, `FAILURE`) and return values. *(Use `ignore_result=True` for fire-and-forget tasks like emails.)*
- **Celery Beat** *(optional)*: Scheduler process for periodic/cron tasks (run only **1** Beat instance in production).

---

## 2. Project Structure

- `app/celery_app.py` — Celery instance, broker/backend URLs, production settings, and `task_routes`.
- `app/tasks.py` — Background tasks:
  - `process_document` → routed to the `heavy` queue (`time.sleep(10)`).
  - `send_email` → routed to the `fast` queue (`ignore_result=True`, `time.sleep(1)`).
- `app/main.py` — FastAPI app with `POST /upload` and `POST /send-email`.

---

## 3. Running the Project

Make sure **Redis** is running on `localhost:6379` first (e.g. `redis-server` or `docker run -p 6379:6379 redis`).

### Start FastAPI
```zsh
uv run -m app.main
# or: uv run uvicorn app.main:app --reload
```
Open Swagger UI at `http://localhost:8002/docs`.

### Start Celery Workers

**Option A — Single worker for all queues (local dev):**
```zsh
uv run celery -A app.celery_app worker -Q default,heavy,fast --loglevel=info
```

**Option B — Separate workers per queue (production pattern):**
- Terminal 1 (`fast` queue):
  ```zsh
  uv run celery -A app.celery_app worker -Q fast --concurrency=8 -n fast@%h --loglevel=info
  ```
- Terminal 2 (`heavy` + `default` queues):
  ```zsh
  uv run celery -A app.celery_app worker -Q heavy,default --concurrency=2 -n heavy@%h --loglevel=info
  ```

### Useful Worker Commands
- Clear old queued tasks from Redis:
  ```zsh
  uv run celery -A app.celery_app purge
  ```

---

## 4. Production Configuration Notes (`app/celery_app.py`)

- **Serialization**: Use `json` (`task_serializer="json"`, `accept_content=["json"]`). Never allow `pickle` in production.
- **Task Discovery**: Set `include=["app.tasks"]` in `Celery(...)` so `-A app.celery_app` loads all task modules automatically.
- **Reliability**:
  - `task_acks_late=True` + `task_reject_on_worker_lost=True`: Only acknowledge tasks after completion, and re-queue if a worker crashes. *(Tasks must be idempotent.)*
  - `worker_prefetch_multiplier=1`: Grab 1 task at a time so one worker doesn't hoard tasks.
- **Timeouts & Memory**:
  - `task_soft_time_limit` / `task_time_limit`: Prevent hung tasks from blocking workers forever.
  - `worker_max_tasks_per_child` / `worker_max_memory_per_child`: Recycle worker processes to prevent memory leaks.
- **Redis `visibility_timeout`**: Must be **greater than** your longest `task_time_limit`, otherwise Redis re-delivers a long-running task to another worker.
- **Queue Routing (`-Q`)**: When `task_routes` assigns tasks to named queues (`heavy`, `fast`), workers must be started with `-Q <queues>` or they will only listen to `task_default_queue`.
- **Unique Node Names (`-n`)**: Pass `-n name@%h` when running multiple workers on the same host to avoid duplicate node name warnings.
- **Retries & `bind=True`**: Setting `bind=True` passes `self` as the first argument to the task function (`def my_task(self, ...)`). Use `autoretry_for=(Exception,)` with `retry_backoff=True` for transient failures.

---

## 5. `uv` & `zsh` Gotchas Learned

- **Project name shadowing**: Don't name the project `celery` in `pyproject.toml` if you're installing `celery` as a dependency.
- **Quote extras in `zsh`**: Use `uv add "celery[redis]"` (unquoted `[redis]` is treated as a glob by `zsh`).
- **Renaming the project folder**: Recreate `.venv` (`rm -rf .venv && uv sync`) because console script shebangs in `.venv/bin/` hardcode the old path.
- **Running modules**: Use `uv run -m app.main` (not `uv run app/main.py` or `uv run -m app.main.py`) so the project root is on `sys.path`.
