
"""In-memory job manager: runs analyses in the background and records live progress events.

Single-process by design (jobs are lost on restart / not shared between workers). Persistent results live in
Supabase when configured; this store only powers the live timeline + polling.
"""
import asyncio
import logging
import uuid
from collections import OrderedDict
from datetime import datetime, timezone

from app.config import get_settings
from app.exceptions import AgentError
from app.models import AnalyzeRequest
from app.services import pipeline

logger = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Job:
    def __init__(self, request: AnalyzeRequest):
        self.id = uuid.uuid4().hex
        self.request = request
        self.status = "queued"
        self.events: list[dict] = []
        self.result: dict | None = None
        self.error: str | None = None
        self.created_at = self.updated_at = _now()

    def add_event(self, event: dict) -> None:
        self.events.append({"seq": len(self.events) + 1, "ts": _now(), **event})
        self.updated_at = _now()

    def snapshot(self) -> dict:
        return {
            "job_id": self.id,
            "status": self.status,
            "company_name": self.request.company_name,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "events": list(self.events),
            "result": self.result,
            "error": self.error,
        }


class JobManager:
    def __init__(self, max_jobs: int = 200, concurrency: int = 2):
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._tasks: set[asyncio.Task] = set()
        self._max_jobs = max_jobs
        self._concurrency = max(1, concurrency)
        self._sem: asyncio.Semaphore | None = None

    def _semaphore(self) -> asyncio.Semaphore:
        if self._sem is None:
            self._sem = asyncio.Semaphore(self._concurrency)
        return self._sem

    def submit(self, request: AnalyzeRequest) -> Job:
        job = Job(request)
        job.add_event({
            "type": "queued",
            "message": "Waiting for a free worker",
        })
        self._jobs[job.id] = job
        self._evict()

        task = asyncio.create_task(self._run(job))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    async def _run(self, job: Job) -> None:
        async with self._semaphore():
            job.status = "running"
            job.add_event({
                "type": "started",
                "message": "Run started",
            })

            try:
                result = await pipeline.run_analysis(
                    job.request,
                    on_event=job.add_event,
                )
                job.result = result.model_dump(mode="json")
                job.status = "completed"

            except Exception as e:  # noqa: BLE001
                logger.error("Job %s failed: %s", job.id, e)
                job.error = (
                    str(e)
                    if isinstance(e, (AgentError, ValueError))
                    else f"{type(e).__name__}: {e}"
                )
                job.status = "failed"
                job.add_event({
                    "type": "error",
                    "message": job.error,
                })

            job.updated_at = _now()

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def _evict(self) -> None:
        while len(self._jobs) > self._max_jobs:
            victim = next(
                (
                    key
                    for key, job in self._jobs.items()
                    if job.status in ("completed", "failed")
                ),
                None,
            )
            if victim is None:
                break
            self._jobs.pop(victim)


_manager: JobManager | None = None


def get_manager() -> JobManager:
    global _manager

    if _manager is None:
        settings = get_settings()
        _manager = JobManager(
            max_jobs=settings.max_stored_jobs,
            concurrency=settings.max_concurrent_jobs,
        )

    return _manager
