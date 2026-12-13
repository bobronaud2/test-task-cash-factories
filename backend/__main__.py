import uvicorn

from backend.config import Settings

settings = Settings.from_environment()
uvicorn.run("backend.main:app", host=settings.host, port=settings.port)
