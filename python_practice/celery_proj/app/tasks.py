import time

from app.celery_app import celery_app

@celery_app.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3, "countdown": 5},
    retry_backoff=True,
    # retry_backoff_max=60,
    # retry_jitter=True,
)
def process_document(self,filename):

    print(f"Processing {filename}")

    time.sleep(10)

    print(f"Completed {filename}")

    return {
        "filename": filename,
        "status": "completed"
    }


@celery_app.task(
    bind=True,
    ignore_result=True,
    autoretry_for=(Exception,),
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
)
def send_email(self, recipient: str, subject: str, body: str):
    """Simulate sending an email in the fast queue."""
    print(f"Sending email to {recipient}: {subject}")

    time.sleep(1)

    print(f"Email sent to {recipient}")