from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="meridian-risk-scorer")

class ScoreRequest(BaseModel):
    account_id: str
    amount_minor: int
    currency: str = "USD"

@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}

@app.post("/v1/score")
def score(req: ScoreRequest) -> dict[str, object]:
    # Deterministic lab stub: flag unusually large minor-unit transfers for review
    flagged = req.amount_minor >= 10_000_000
    return {
        "account_id": req.account_id,
        "risk_score": 0.85 if flagged else 0.10,
        "decision": "review" if flagged else "allow",
    }
