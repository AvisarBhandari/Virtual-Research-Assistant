import uuid

from fastapi import BackgroundTasks

from app.core.database import session_local
from app.services.document_processing_service import DocumentProcessingService


def run_processing_job(document_id: uuid.UUID) -> None:
    """Runs after the HTTP response has been sent.

    It must open its OWN database session: the request's session is closed as soon as the response is sent.
    """
    db = session_local()
    try:
        DocumentProcessingService.process_document(db, document_id)
    finally:
        db.close()


def enqueue_processing(background_tasks: BackgroundTasks, document_id: uuid.UUID) -> None:
    """The ONE place that decides how processing jobs are started.

    Today: FastAPI BackgroundTasks. Later: Celery's .delay() goes here.
    """
    background_tasks.add_task(run_processing_job, document_id)