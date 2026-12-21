"""Production pipeline: stages, checklists, tasks and progress."""
from __future__ import annotations

from datetime import date

from .models import ProductionTask, TaskStatus
from .utils import parse_date, safe_divide
from .validation import ConflictError, NotFoundError, require_nonempty

STAGES = ["idea", "research", "script", "record", "edit", "mix", "master",
          "review", "publish", "promote"]

DEFAULT_CHECKLIST = {
    "idea": ["Write the episode pitch", "Check audience fit"],
    "research": ["Gather sources", "Prepare guest questions"],
    "script": ["Draft the outline", "Write intro and outro"],
    "record": ["Test levels", "Record the session", "Back up raw audio"],
    "edit": ["Cut silences and mistakes", "Assemble segments"],
    "mix": ["Balance levels", "Add music and effects"],
    "master": ["Normalize loudness", "Export final audio"],
    "review": ["Listen end to end", "Check show notes and chapters"],
    "publish": ["Upload audio", "Publish feed entry"],
    "promote": ["Share episode post", "Notify mailing list"],
}


class WorkflowService:
    def __init__(self):
        self._tasks: dict[str, ProductionTask] = {}
        self._counter = 0
        self._episode_stage: dict[str, str] = {}

    def create_task(self, episode_id, title, stage="idea", assignee="",
                    due_date="", estimate_minutes=30) -> ProductionTask:
        stage = str(stage).lower()
        if stage not in STAGES:
            raise ConflictError(f"unknown stage {stage!r}; expected one of {STAGES}")
        self._counter += 1
        task = ProductionTask(
            id=f"task-{self._counter}", episode_id=str(episode_id),
            title=require_nonempty(title, "title", max_length=200), stage=stage,
            assignee=str(assignee or ""),
            due_date=parse_date(due_date).isoformat() if due_date else "",
            estimate_minutes=max(1, int(estimate_minutes)),
        )
        self._tasks[task.id] = task
        return task

    def create_checklist(self, episode_id, assignee="", due_date="") -> list:
        tasks = []
        for stage in STAGES:
            for title in DEFAULT_CHECKLIST[stage]:
                tasks.append(self.create_task(episode_id, title, stage, assignee, due_date))
        self._episode_stage[str(episode_id)] = "idea"
        return tasks

    def get_task(self, task_id: str) -> ProductionTask:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise NotFoundError(f"task {task_id!r} not found") from None

    def tasks_for_episode(self, episode_id: str, stage=None) -> list:
        tasks = [t for t in self._tasks.values() if t.episode_id == str(episode_id)]
        if stage:
            tasks = [t for t in tasks if t.stage == str(stage).lower()]
        return sorted(tasks, key=lambda t: (STAGES.index(t.stage), t.id))

    def set_task_status(self, task_id: str, status: str) -> ProductionTask:
        task = self.get_task(task_id)
        target = str(status).lower()
        if target not in {s.value for s in TaskStatus}:
            raise ConflictError(f"unknown task status {target!r}")
        task.status = target
        return task

    def complete_task(self, task_id: str) -> ProductionTask:
        return self.set_task_status(task_id, "done")

    def complete_stage(self, episode_id: str, stage: str) -> list:
        tasks = self.tasks_for_episode(episode_id, stage)
        for task in tasks:
            task.status = TaskStatus.DONE.value
        return tasks

    def progress(self, episode_id: str) -> dict:
        tasks = self.tasks_for_episode(episode_id)
        done = sum(1 for t in tasks if t.status == "done")
        by_stage = {}
        for stage in STAGES:
            stage_tasks = [t for t in tasks if t.stage == stage]
            if stage_tasks:
                by_stage[stage] = {
                    "done": sum(1 for t in stage_tasks if t.status == "done"),
                    "total": len(stage_tasks),
                }
        return {"episode_id": str(episode_id), "done": done, "total": len(tasks),
                "percent": round(safe_divide(done, len(tasks)) * 100, 1),
                "by_stage": by_stage,
                "current_stage": self.current_stage(episode_id)}

    def current_stage(self, episode_id: str) -> str:
        tasks = self.tasks_for_episode(episode_id)
        for stage in STAGES:
            stage_tasks = [t for t in tasks if t.stage == stage]
            if stage_tasks and any(t.status != "done" for t in stage_tasks):
                return stage
        return "promote" if tasks else self._episode_stage.get(str(episode_id), "idea")

    def advance_stage(self, episode_id: str) -> str:
        current = self.current_stage(episode_id)
        self.complete_stage(episode_id, current)
        return self.current_stage(episode_id)

    def overdue_tasks(self, today=None) -> list:
        reference = parse_date(today) if today else date.today()
        return [t for t in self._tasks.values()
                if t.due_date and parse_date(t.due_date) < reference
                and t.status != "done"]

    def workload_by_assignee(self) -> dict:
        workload: dict[str, dict] = {}
        for task in self._tasks.values():
            if task.status == "done":
                continue
            entry = workload.setdefault(task.assignee or "unassigned",
                                        {"open_tasks": 0, "estimate_minutes": 0})
            entry["open_tasks"] += 1
            entry["estimate_minutes"] += task.estimate_minutes
        return workload

    def export(self) -> dict:
        return {"tasks": [t.to_dict() for t in self._tasks.values()],
                "episode_stage": dict(self._episode_stage)}

    def import_data(self, data: dict) -> None:
        for row in data.get("tasks", []):
            task = ProductionTask.from_dict(row)
            self._tasks[task.id] = task
        self._episode_stage.update(data.get("episode_stage", {}))
