from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .routers.recap import router as recap_router

app = FastAPI(title="CZAI Narrator API")

_OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=str(_OUTPUT_DIR)), name="outputs")
app.include_router(recap_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
