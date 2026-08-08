"""
FastAPI application entrypoint.

Run with: uvicorn src.main:app --reload
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.channels import email_channel, messenger, website, whatsapp
from src.config import get_settings
from src.schemas import HealthResponse
from src.utils.logger import configure_logging, get_logger

settings = get_settings()
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("app_startup", env=settings.app_env)
    yield


app = FastAPI(
    title="AI Omnichannel Support Agent",
    description=(
        "AI-powered customer support that unifies website chat, WhatsApp, email, and "
        "Messenger, backed by a RAG knowledge base, an internal/external CRM, and "
        "Slack-based human escalation."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.website_widget_allowed_origins.split(",")],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

app.include_router(website.router)
app.include_router(whatsapp.router)
app.include_router(messenger.router)
app.include_router(email_channel.router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", app_env=settings.app_env)

