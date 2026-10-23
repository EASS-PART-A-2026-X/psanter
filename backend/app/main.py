from fastapi import FastAPI

app = FastAPI(title="CV Proof API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
