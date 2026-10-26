from fastapi import FastAPI

app = FastAPI(title="Psanter API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
