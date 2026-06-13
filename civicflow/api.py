# FastAPI service for the delay predictor and requirements agent

from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from civicflow.config import (
    ALLOWED_HOSTS,
    API_KEYS,
    MODELS_DIR,
    CORS_ORIGINS,
    MAX_PLAN_FILES,
    OPENAI_DAILY_CALLS,
    RATE_LIMIT_PER_MIN,
)

logger = logging.getLogger(__name__)


# Application lifespan: load models once at startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    from civicflow.model import load_models

    try:
        clf, reg, encoders = load_models()
        app.state.clf = clf
        app.state.reg = reg
        app.state.encoders = encoders
        app.state.models_loaded = True
        logger.info("CivicFlow models loaded successfully.")
    except Exception as exc:
        logger.warning("Models could not be loaded at startup: %s", exc)
        app.state.clf = None
        app.state.reg = None
        app.state.encoders = None
        app.state.models_loaded = False

    if not API_KEYS:
        logger.warning(
            "CIVICFLOW_API_KEYS is empty: API authentication is DISABLED. "
            "Set it in production to require an X-API-Key header on data endpoints."
        )

    yield  # Server runs here

    # Cleanup (nothing to do for joblib objects)
    app.state.models_loaded = False


app = FastAPI(
    title="CivicFlow API",
    description=(
        "Honolulu building-permit delay predictor and DPP requirements agent.\n\n"
        "Run `civicflow serve` to start the server, or `civicflow train` to build "
        "the model files first."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# Restrict which Host headers are accepted (defends against host-header attacks)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

# Allow the configured browser origins (the Next.js app) to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
    expose_headers=["X-Request-ID"],
)


