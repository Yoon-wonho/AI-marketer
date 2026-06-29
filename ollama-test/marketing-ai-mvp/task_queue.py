"""
task_queue.py
#6 비동기 작업 큐 (asyncio.Queue 기반)

영상 생성, 채널 배포 등 시간이 오래 걸리는 작업을
비동기 큐로 관리합니다. Redis 없이 Python 내장 asyncio만 사용합니다.
"""

import asyncio
import uuid
from datetime import datetime
from collections import deque
from typing import Callable, Any

# 전역 작업 큐 및 결과 저장소
_task_queue: asyncio.Queue = asyncio.Queue(maxsize=100)
_task_registry: dict[str, dict] = {}  # task_id → 상태
_completed: deque = deque(maxlen=200)  # 완료된 작업 기록
_worker_running: bool = False


def create_task(
    task_type: str,
    payload: dict,
    priority: int = 5,  # 1=높음, 10=낮음 (미래 확장용)
) -> str:
    """작업을 큐에 등록합니다. task_id를 반환합니다."""
    task_id = str(uuid.uuid4())[:8]
    task = {
        "task_id": task_id,
        "task_type": task_type,
        "payload": payload,
        "priority": priority,
        "status": "queued",
        "created_at": datetime.now().isoformat(),
        "started_at": None,
        "completed_at": None,
        "result": None,
        "error": None,
    }
    _task_registry[task_id] = task

    try:
        _task_queue.put_nowait(task)
        print(f"[TaskQueue] 작업 등록: {task_type} (ID: {task_id})")
    except asyncio.QueueFull:
        task["status"] = "failed"
        task["error"] = "큐가 가득 찼습니다. 잠시 후 다시 시도하세요."

    return task_id


def get_task_status(task_id: str) -> dict | None:
    """작업 상태를 조회합니다."""
    return _task_registry.get(task_id)


def get_queue_stats() -> dict:
    """큐 상태를 반환합니다."""
    all_tasks = list(_task_registry.values())
    return {
        "queue_size": _task_queue.qsize(),
        "total_tasks": len(all_tasks),
        "queued":    sum(1 for t in all_tasks if t["status"] == "queued"),
        "running":   sum(1 for t in all_tasks if t["status"] == "running"),
        "completed": sum(1 for t in all_tasks if t["status"] == "completed"),
        "failed":    sum(1 for t in all_tasks if t["status"] == "failed"),
        "recent_completed": list(_completed)[-10:],
        "worker_running": _worker_running,
    }


def list_tasks(status: str | None = None) -> list[dict]:
    """작업 목록 조회."""
    tasks = list(_task_registry.values())
    if status:
        tasks = [t for t in tasks if t["status"] == status]
    return sorted(tasks, key=lambda x: x["created_at"], reverse=True)


# ─────────────────────────────────────────────
# Worker (FastAPI lifespan에서 백그라운드로 실행)
# ─────────────────────────────────────────────
async def process_task(task: dict, handler_map: dict[str, Callable]) -> None:
    """단일 작업을 처리합니다."""
    task_id = task["task_id"]
    task_type = task["task_type"]

    task["status"] = "running"
    task["started_at"] = datetime.now().isoformat()
    print(f"[TaskQueue] 작업 시작: {task_type} (ID: {task_id})")

    handler = handler_map.get(task_type)
    if not handler:
        task["status"] = "failed"
        task["error"] = f"알 수 없는 작업 유형: {task_type}"
        return

    try:
        if asyncio.iscoroutinefunction(handler):
            result = await handler(task["payload"])
        else:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, lambda: handler(task["payload"]))

        task["status"] = "completed"
        task["result"] = result
        print(f"[TaskQueue] 작업 완료: {task_type} (ID: {task_id})")

    except Exception as e:
        task["status"] = "failed"
        task["error"] = str(e)
        print(f"[TaskQueue] 작업 실패: {task_type} (ID: {task_id}) — {e}")

    finally:
        task["completed_at"] = datetime.now().isoformat()
        _completed.append({
            "task_id": task_id,
            "task_type": task_type,
            "status": task["status"],
            "completed_at": task["completed_at"],
        })


async def worker(handler_map: dict[str, Callable]) -> None:
    """큐에서 작업을 꺼내 처리하는 워커 코루틴."""
    global _worker_running
    _worker_running = True
    print("[TaskQueue] Worker 시작.")

    while True:
        try:
            task = await asyncio.wait_for(_task_queue.get(), timeout=5.0)
            await process_task(task, handler_map)
            _task_queue.task_done()
        except asyncio.TimeoutError:
            # 큐 비어있음 — 계속 대기
            continue
        except Exception as e:
            print(f"[TaskQueue] Worker 오류: {e}")
            await asyncio.sleep(1)
