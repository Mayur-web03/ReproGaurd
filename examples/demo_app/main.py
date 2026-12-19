"""Small FastAPI app with a deliberate /orders KeyError for local replay."""

from fastapi import FastAPI

from reproguard import ReproGuardMiddleware

app = FastAPI(title="ReproGuard demo")
app.add_middleware(
    ReproGuardMiddleware,
    output_dir=".reproguard/bundles",
    app_version="demo",
)


@app.post("/orders")
async def create_order(order: dict) -> dict[str, float]:
    """Calculate order total; an item missing qty intentionally crashes."""
    total = sum(item["price"] * item["qty"] for item in order["items"])
    return {"total": total}
