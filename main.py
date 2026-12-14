from contextlib import asynccontextmanager
from pathlib import Path
from sqlite3 import IntegrityError
from typing import Optional

from fastapi import FastAPI, HTTPException, Path as RouteKey, Query
from fastapi.staticfiles import StaticFiles

from models import Change, Priority, Status, Task
from repository import Repository

ROOT = Path(__file__).parent
key_param = RouteKey(gt=0, le=2**63 - 1)


def required(value):
    """Преобразовать пустой результат операции в ошибку API."""
    if not value:
        raise HTTPException(404, "Задача не найдена")
    return value


def create_app(path=ROOT / "tasks.db"):
    """Фабрика позволяет подменять путь к базе в тестах."""
    repo = Repository(path)

    @asynccontextmanager
    async def lifespan(app):
        await repo.init()
        yield

    app = FastAPI(title="TaskFlow", lifespan=lifespan)

    @app.get("/api/categories")
    async def categories():
        return await repo.categories()

    @app.get("/api/tasks")
    async def tasks(q: str = Query("", max_length=100),
                    category_id: Optional[int] = Query(None, gt=0, le=2**63 - 1),
                    status: Optional[Status] = None, priority: Optional[Priority] = None):
        return await repo.tasks(q, category_id, status, priority)

    @app.get("/api/tasks/{key}")
    async def read(key: int = key_param):
        return required(await repo.get(key))

    async def save(task, key=None):
        try:
            return {"id": required(await repo.save(task, key))}
        except IntegrityError:
            raise HTTPException(422, "Проверьте категорию и поля задачи")

    @app.post("/api/tasks", status_code=201)
    async def create(task: Task):
        return await save(task)

    @app.put("/api/tasks/{key}")
    async def replace(task: Task, key: int = key_param):
        return await save(task, key)

    @app.patch("/api/tasks/{key}")
    async def change(data: Change, key: int = key_param):
        required(await repo.change(key, data.status))
        return {"id": key}

    @app.delete("/api/tasks/{key}", status_code=204)
    async def delete(key: int = key_param):
        required(await repo.delete(key))

    app.mount("/", StaticFiles(directory=ROOT / "static", html=True))
    return app


app = create_app()
