from fastapi import FastAPI

from app.tasks import process_document, send_email

app = FastAPI()


@app.post("/upload")
def upload_document(filename: str):

    task = process_document.delay(filename)

    return {
        "task_id": task.id,
        "status": "submitted"
    }


@app.post("/send-email")
def trigger_email(recipient: str, subject: str, body: str):

    task = send_email.delay(recipient, subject, body)

    return {
        "task_id": task.id,
        "status": "queued"
    }

if "__main__"==__name__:
    import uvicorn
    uvicorn.run(app, host="localhost", port=8002)