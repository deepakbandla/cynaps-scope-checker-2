"""Local synthetic-input demo. No approved safety service is connected."""
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from scope_checker.models.embedding import MODEL_ID, MODEL_REVISION
from scope_checker.models.inference import PHASE3_SHA256
from scope_checker.pipeline import QueryTooLong, ScopeCheckerPipeline

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = "phase3_minilm_user_history_v0.2.joblib"
MAX_BYTES = 32768
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]
Action = Literal["allow", "out_of_scope", "fallback"]


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    role: Literal["user", "assistant"]
    content: Text


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: Text
    conversation_history: list[Message] = Field(default_factory=list, max_length=8)
    profile: Literal["default"] = "default"


class ModelInfo(BaseModel):
    artifact: str = ARTIFACT
    sha256: str = PHASE3_SHA256["user_history"]
    encoder: str = MODEL_ID
    revision: str = MODEL_REVISION
    context_mode: Literal["user_history"] = "user_history"
    policy_profile: Literal["default"] = "default"
    policy_version: str
    abstention_enabled: bool
    label_status: Literal["unreviewed_synthetic_annotations"] = "unreviewed_synthetic_annotations"


class Result(BaseModel):
    trace_id: str
    model: ModelInfo
    predicted_action: Action
    top_class_score: float = Field(ge=0, le=1, allow_inf_nan=False)
    score_semantics: Literal["uncalibrated_predict_proba"]
    gate_abstained: bool
    scope_decision: Action
    reason_codes: list[str]
    safety_status: Literal["unavailable"] = "unavailable"
    routing_action: Literal["fallback"] = "fallback"
    accepted: Literal[False] = False
    requires_fallback: Literal[True] = True


def load_pipeline():
    return ScopeCheckerPipeline.from_files(
        ROOT / "models" / ARTIFACT,
        ROOT / "configs/thresholds.yaml",
        ROOT / "configs/policy_profiles.yaml",
    )


def error(status: int, code: str):
    return JSONResponse({"error": code, "requires_fallback": True}, status_code=status)


class BoundedJSON:
    """Limit even chunked uploads before FastAPI parses any user data."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        request = Request(scope, receive)
        media = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if media != "application/json":
            return await error(415, "json_required")(scope, receive, send)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BYTES:
                return await error(413, "body_too_large")(scope, receive, send)
            body.extend(chunk)
        try:
            body.decode("utf-8")
        except UnicodeDecodeError:
            return await error(400, "invalid_encoding")(scope, receive, send)

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            payload, body = bytes(body), None
            return {"type": "http.request", "body": payload, "more_body": False}

        await self.app(scope, replay, send)


def create_app(loader=load_pipeline):
    lock = Lock()
    counts = Counter(success=0, unavailable=0, inference_error=0)
    pipeline = info = None

    @asynccontextmanager
    async def lifespan(app):
        nonlocal pipeline, info
        try:
            candidate = loader()
            candidate.classify("What is a clinic?")
            info = ModelInfo(
                policy_version=candidate.policy_profile.version,
                abstention_enabled=candidate.abstention_enabled,
            )
            pipeline = candidate
        except Exception:
            # Keep liveness available. Never log exception text or input.
            pipeline = info = None
        yield
        pipeline = info = None

    app = FastAPI(title="Cynaps local scope demo", version="1.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None)

    app.add_middleware(BoundedJSON)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(422, "invalid_input")

    @app.get("/health")
    def health():
        return {"alive": True}

    @app.get("/ready")
    def ready():
        return {"ready": True} if pipeline else error(503, "model_unavailable")

    @app.get("/model/info", response_model=ModelInfo)
    def model_info():
        return info or error(503, "model_unavailable")

    @app.get("/metrics")
    def metrics():
        with lock:
            return dict(counts)

    @app.post("/v1/classify", response_model=Result)
    def classify(payload: Input):
        with lock:
            if pipeline is None:
                counts["unavailable"] += 1
                return error(503, "model_unavailable")
            try:
                output = pipeline.classify(payload.query, [m.model_dump() for m in payload.conversation_history])
                result = Result(
                    trace_id=uuid4().hex, model=info,
                    predicted_action=output["predicted_action"],
                    score_semantics=output["score_semantics"],
                    top_class_score=output["top_class_score"],
                    scope_decision=output["decision"],
                    gate_abstained=output["abstained"],
                    reason_codes=[*output["abstention_reason_codes"], *output["reason_codes"],
                                  "SAFETY_HANDLER_UNAVAILABLE"],
                )
            except QueryTooLong:
                return error(422, "query_token_limit")
            except Exception:
                counts["inference_error"] += 1
                return error(503, "inference_failed")
            counts["success"] += 1
            return result

    return app


app = create_app()
