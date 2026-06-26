"""
Orchestrator API – Error Response Standard Demo
================================================
Run:  uvicorn app.main:app --reload
Docs: http://localhost:8000/docs
"""

from fastapi import FastAPI
from app.error_handlers import register_exception_handlers
from app.routers import demo

app = FastAPI(
    title="Orchestrator API – Error Standard Demo",
    version="1.0.0",
    description="Demonstrates the team-wide error response standard (11_error_standard.md)",
)

register_exception_handlers(app)
app.include_router(demo.router, prefix="/demo", tags=["Demo Endpoints"])

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
