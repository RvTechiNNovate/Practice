from celery import Celery

celery_app = Celery(
    "document_processor",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/1",
    include=["app.tasks"],
)

celery_app.conf.update(
    # 1. Serialization & Timezone
    task_serializer="json",
    accept_content=["json"],       # Never allow "pickle" in prod (security risk)
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,

    # 2. Reliability (Prevent losing tasks if a worker crashes)
    task_acks_late=True,           # Acknowledge AFTER task finishes, not when picked up
    task_reject_on_worker_lost=True,  # Re-queue if worker is killed (e.g. OOM)
    worker_prefetch_multiplier=1,  # Grab 1 task at a time (prevents hoarding)

    # 3. Timeouts (Prevent hung tasks from freezing workers forever)
    task_soft_time_limit=300,      # Raises SoftTimeLimitExceeded at 5 min (cleanup/log)
    task_time_limit=360,           # Hard-kills worker process at 6 min

    # 4. Memory Leak Protection
    worker_max_tasks_per_child=1000,   # Restart child process after 1000 tasks
    worker_max_memory_per_child=200000, # Or restart if memory exceeds ~200MB (KB)

    # 5. Result Backend Hygiene
    result_expires=3600,           # Auto-delete results from Redis after 1 hour
    task_track_started=True,       # Report "STARTED" state (otherwise stays "PENDING")

    # 6. Broker Stability (Redis-specific)
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "visibility_timeout": 3600, # Must be > longest task_time_limit!
    },

    # # 7. Separate Queues (Optional, for scaling)
    task_default_queue="default",
    task_routes={
        "app.tasks.process_document": {"queue": "heavy"},
        "app.tasks.send_email": {"queue": "fast"},
    },
)