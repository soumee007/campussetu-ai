import os

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from google.api_core.exceptions import GoogleAPIError

from backend.app.api.hostel import router as hostel_router
from backend.app.api.grievances import router as grievances_router
from backend.app.api.phishing import router as phishing_router
from backend.app.api.workspaces import router as workspaces_router
from backend.app.core.firebase import get_firestore_client


app = FastAPI(
    title="CAMPUSSETU AI API",
    version="0.1.0",
    description="Authenticated campus workflows with role-restricted case review and private evidence access.",
)

cors_origins = [
    origin.strip()
    for origin in os.environ.get(
        "CAMPUSSETU_CORS_ORIGINS",
        "http://127.0.0.1:8765,http://localhost:8765",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", "X-File-Name"],
)
app.include_router(hostel_router, prefix="/api/v1")
app.include_router(grievances_router, prefix="/api/v1")
app.include_router(phishing_router, prefix="/api/v1")
app.include_router(workspaces_router, prefix="/api/v1")


@app.middleware("http")
async def disable_api_response_caching(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health", tags=["Operations"])
def health():
    return {"status": "ok", "service": "campussetu-api"}


@app.get("/ready", tags=["Operations"])
def ready(db=Depends(get_firestore_client)):
    try:
        next(db.collection("__campussetu_health").limit(1).stream(), None)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firestore readiness check failed.",
        ) from error
    return {"status": "ready", "firestore": "connected"}
