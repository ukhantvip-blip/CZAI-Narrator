from fastapi import FastAPI

app = FastAPI(title="CZAI Narrator API")


@app.get("/health")
async def health():
    return {"status": "ok"}
