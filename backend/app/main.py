from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import chat, conditions, medications, predict, providers, telehealth, triage
from app.core.config import get_settings
from otc_module.routers.otc_symptom_safety import router as otc_router
from app.api.routes.combined_prediction import router as combined_router
settings = get_settings()

app = FastAPI(title="SymptomPredict API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # In development, accept the Expo web preview on any localhost port
    # (Metro moves to 8082+ when 8081 is taken). Native apps don't use CORS.
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?" if settings.app_env == "development" else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (predict.router, triage.router, chat.router, conditions.router, providers.router, medications.router, telehealth.router):
    app.include_router(r, prefix="/api/v1")


# Register the OTC workflow once.
app.include_router(otc_router, prefix="/api/v1")
app.include_router(combined_router, prefix="/api/v1")

@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}
