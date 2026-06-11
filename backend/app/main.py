from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import lineage, pipelines, executions, analysis
from app.services.scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title="Data Lineage & Pipeline Orchestration", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(lineage.router)
app.include_router(pipelines.router)
app.include_router(executions.router)
app.include_router(analysis.router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
