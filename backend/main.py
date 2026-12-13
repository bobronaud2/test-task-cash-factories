from fastapi import FastAPI

from apps.animals.backend.router import router as animals_router
from apps.calendar.backend.router import router as calendar_router
from apps.companion.backend.router import router as companion_router
from apps.quizzes.backend.router import router as quizzes_router
from apps.retail.backend.router import router as retail_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Пять идей",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    for slug, router in (
        ("calendar", calendar_router),
        ("quizzes", quizzes_router),
        ("companion", companion_router),
        ("animals", animals_router),
        ("retail", retail_router),
    ):
        app.include_router(router, prefix=f"/api/{slug}", tags=[slug])

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "stage": "scaffold"}

    return app


app = create_app()
