"""Authenticated HTTP interface for the single-host operational pilot."""

from contextlib import asynccontextmanager
import asyncio
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError as ModelValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .config import Settings
from .contracts import CONTRACT_VERSION, ValidationError as ContractError, catalog, evaluate, validate_policy
from .grid_csv import parse_grid_csv
from .application_csv import ApplicationCsvError, csv_schema, csv_template, parse_application_csv
from .store import Store, StoreError


Identifier = Annotated[str, Field(strict=True, min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ProfileInput(StrictModel):
    id: Identifier
    app_id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=120)]
    policy: dict[str, Any]


class SourceInput(StrictModel):
    id: Identifier
    kind: Literal["sensor", "forecast", "report", "assay", "registry", "fixture", "calibration", "manifest", "transaction", "observation", "other"]
    reference: Annotated[str, Field(min_length=1, max_length=300)]
    digest: Annotated[str | None, Field(pattern=r"^[a-f0-9]{64}$")] = None
    subject: Identifier | None = None


class RecordInput(StrictModel):
    app_id: Identifier
    profile_id: Identifier
    subject: Identifier
    occurred_at: Annotated[str, Field(min_length=20, max_length=40)]
    sources: Annotated[list[Identifier], Field(min_length=1, max_length=32)]
    inputs: dict[str, Any]
    supersedes: Identifier | None = None


class BatchItem(StrictModel):
    request_id: Identifier
    payload: RecordInput


class BatchInput(StrictModel):
    items: Annotated[list[BatchItem], Field(min_length=1, max_length=100)]


class ReviewInput(StrictModel):
    decision: Literal["acknowledged", "investigating", "resolved"]
    note: Annotated[str, Field(max_length=500)] = ""


class LearningPreviewInput(StrictModel):
    group_id: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    baseline: Annotated[str, Field(min_length=1, max_length=80)] | bool
    expected_count: Annotated[int, Field(strict=True, ge=0)]
    expected_head: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    expected_state_digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    learning_rate: Annotated[str, Field(min_length=1, max_length=32)] = "0.2"
    min_history: Annotated[int, Field(strict=True, ge=0, le=1000)] = 5


class ProspectivePreviewInput(StrictModel):
    profile_id: Identifier
    subject: Identifier
    model_id: Identifier | None = None
    data_mode: Literal["synthetic", "field"]
    learning_rate: Annotated[str, Field(min_length=1, max_length=32)] = "0.2"
    min_history: Annotated[int, Field(strict=True, ge=0, le=1000)] = 5
    baseline: Annotated[str, Field(min_length=1, max_length=80)] | bool
    target_at: Annotated[str | None, Field(min_length=20, max_length=40)] = None
    window_start: Annotated[str | None, Field(min_length=20, max_length=40)] = None
    window_end: Annotated[str | None, Field(min_length=20, max_length=40)] = None
    forecast_source_id: Identifier
    observation_source_id: Identifier


class ProspectiveRegistrationInput(ProspectivePreviewInput):
    expected_count: Annotated[int, Field(strict=True, ge=0)]
    expected_head: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    expected_state_digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    expected_preview_digest: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ProspectiveOutcomeInput(StrictModel):
    observation: Annotated[str, Field(min_length=1, max_length=80)] | bool
    observed_at: Annotated[str, Field(min_length=20, max_length=40)]
    source_id: Identifier


class PilotInput(StrictModel):
    id: Identifier
    name: Annotated[str, Field(min_length=1, max_length=120)]
    profile_id: Identifier
    subjects: Annotated[list[Identifier], Field(min_length=1, max_length=100)]
    window_start: Annotated[str, Field(min_length=20, max_length=40)]
    window_end: Annotated[str, Field(min_length=20, max_length=40)]
    window_seconds: Annotated[int, Field(strict=True, ge=1, le=315_537_897_600)]
    data_mode: Literal["synthetic", "field"]
    event_definition: Annotated[str, Field(min_length=1, max_length=500)]
    forecast_source_id: Identifier
    observation_source_id: Identifier


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _strict_json(raw: bytes | str) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("non-finite JSON number")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


class RequestBoundary:
    """Bound both declared and streamed bodies before JSON/CSV parsing."""

    def __init__(self, app, max_body_bytes: int, body_timeout_seconds: float = 10.0):
        self.app = app
        self.limit = max_body_bytes
        self.body_timeout_seconds = body_timeout_seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}

        async def secure_send(message):
            if message["type"] == "http.response.start":
                additions = [
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"x-frame-options", b"DENY"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", b"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
                ]
                message = dict(message)
                # Override framework/static cache headers for submitted evidence.
                keys = {key for key, _ in additions}
                message["headers"] = [(key, value) for key, value in message.get("headers", []) if key.lower() not in keys] + additions
            await send(message)

        async def reject(status, code, message):
            response = JSONResponse({"error": {"code": code, "message": message}}, status_code=status)
            await response(scope, receive, secure_send)

        if scope.get("method") in {"POST", "PUT", "PATCH"}:
            raw_length = headers.get(b"content-length")
            if raw_length is not None:
                try:
                    length = int(raw_length)
                except ValueError:
                    await reject(400, "invalid_length", "Invalid request length.")
                    return
                if length < 0 or length > self.limit:
                    await reject(413, "body_too_large", "Request exceeds the configured size limit.")
                    return
            media_type = headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower()
            path = scope.get("path", "")
            csv_path = path == "/api/import/csv" or re.fullmatch(
                r"/api/pilots/[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}/import/csv", path
            ) or re.fullmatch(
                r"/api/applications/[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}/(?:preview|import)/csv", path
            )
            expected = b"text/csv" if csv_path else b"application/json"
            if media_type != expected:
                await reject(415, "content_type", "Use the documented JSON or CSV content type.")
                return
            body = bytearray()
            try:
                async with asyncio.timeout(self.body_timeout_seconds):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        body.extend(message.get("body", b""))
                        if len(body) > self.limit:
                            await reject(413, "body_too_large", "Request exceeds the configured size limit.")
                            return
                        if not message.get("more_body", False):
                            break
            except TimeoutError:
                await reject(408, "body_timeout", "Request body did not arrive within the permitted time.")
                return
            if media_type == b"application/json":
                try:
                    parsed = _strict_json(bytes(body))
                    # JSON exponent overflow can produce infinity without a named constant.
                    _json(parsed)
                except (ValueError, UnicodeError, RecursionError):
                    await reject(422, "invalid_json", "Use finite JSON values and unique object keys.")
                    return
            delivered = False

            async def bounded_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            await self.app(scope, bounded_receive, secure_send)
            return
        await self.app(scope, receive, secure_send)


def create_app(settings: Settings | None = None, store: Store | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = store or Store(settings.db_path)

    @asynccontextmanager
    async def lifespan(app):
        result = await run_in_threadpool(store.verify)
        if not result["ok"]:
            raise RuntimeError("Stored evidence integrity failed; inspect with the offline verifier.")
        yield

    app = FastAPI(title="Recognition Operations", version=__version__, docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.store = store
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
    app.add_middleware(RequestBoundary, max_body_bytes=settings.max_body_bytes)
    digests = {role: hashlib.sha256(value.encode("ascii")).digest() for role, value in settings.tokens.items()}

    def role(authorization: Annotated[str | None, Header()] = None) -> str:
        token = ""
        if authorization and len(authorization) <= 256:
            scheme, _, value = authorization.partition(" ")
            if scheme.lower() == "bearer":
                token = value
        supplied = hashlib.sha256(token.encode("utf-8")).digest()
        found = None
        for name, digest in digests.items():
            if secrets.compare_digest(supplied, digest):
                found = name
        if found is None:
            raise HTTPException(401, detail="Authentication required.", headers={"WWW-Authenticate": "Bearer"})
        return found

    def writer(actor: Annotated[str, Depends(role)]) -> str:
        if actor not in {"admin", "operator"}:
            raise HTTPException(403, detail="This role cannot change records.")
        return actor

    def admin(actor: Annotated[str, Depends(role)]) -> str:
        if actor != "admin":
            raise HTTPException(403, detail="Administrator role required.")
        return actor

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Pydantic's default includes submitted values; do not echo sensitive input.
        fields = [".".join(str(item) for item in error["loc"]) for error in exc.errors()[:20]]
        return JSONResponse({"error": {"code": "invalid_request", "message": "Request does not match the documented schema.", "fields": fields}}, status_code=422)

    @app.exception_handler(ContractError)
    async def invalid_contract(request, exc):
        return JSONResponse({"error": {"code": exc.code, "message": str(exc), "field": exc.field}}, status_code=422)

    @app.exception_handler(StoreError)
    async def invalid_store(request, exc):
        status = 503 if type(exc).__name__ == "IntegrityError" else getattr(exc, "status_code", 422)
        error = {"code": exc.code, "message": str(exc), "field": exc.field}
        row = getattr(exc, "row", None)
        if type(row) is int and 2 <= row <= 101:
            error["row"] = row
        return JSONResponse({"error": error}, status_code=status)

    @app.exception_handler(ApplicationCsvError)
    async def invalid_application_csv(request, exc):
        return JSONResponse({"error": {"code": exc.code, "message": str(exc),
                                       "field": exc.field, "row": exc.row}}, status_code=422)

    @app.exception_handler(sqlite3.Error)
    async def database_error(request, exc):
        return JSONResponse({"error": {"code": "database_unavailable", "message": "Database unavailable; retry without changing the request ID."}}, status_code=503, headers={"Retry-After": "3"})

    @app.get("/healthz", include_in_schema=False)
    def health():
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def ready():
        try:
            ok = store.readiness()
        except (sqlite3.Error, OSError, StoreError):
            ok = False
        return JSONResponse({"status": "ready" if ok else "unavailable"}, status_code=200 if ok else 503)

    @app.get("/api/session")
    def session(actor: Annotated[str, Depends(role)]):
        return {"role": actor, "version": __version__}

    @app.get("/api/catalog")
    def get_catalog(actor: Annotated[str, Depends(role)]):
        return {"applications": catalog(), "contract_version": CONTRACT_VERSION}

    @app.get("/api/applications/{app_id}/csv-schema")
    def application_csv_schema(app_id: Identifier, actor: Annotated[str, Depends(role)]):
        return csv_schema(app_id)

    @app.get("/api/applications/{app_id}/template.csv")
    def application_csv_template(app_id: Identifier, actor: Annotated[str, Depends(role)]):
        content = csv_template(app_id)
        return Response(content, media_type="text/csv", headers={
            "Content-Disposition": f'attachment; filename="{app_id}-template.csv"'
        })

    def application_csv_items(app_id: str, raw: bytes) -> list[dict]:
        items = parse_application_csv(app_id, raw)
        try:
            parsed = BatchInput.model_validate({"items": items})
            return [item.model_dump(exclude_none=True) for item in parsed.items]
        except ModelValidationError:
            raise ApplicationCsvError("invalid_csv_envelope", "record",
                                      "CSV envelope fields must match the record schema.") from None

    @app.post("/api/applications/{app_id}/preview/csv")
    async def preview_application_csv(app_id: Identifier, request: Request,
                                      actor: Annotated[str, Depends(writer)]):
        items = application_csv_items(app_id, await request.body())
        return await run_in_threadpool(store.preview_application_batch, app_id, items, actor, evaluate)

    @app.post("/api/applications/{app_id}/import/csv")
    async def import_application_csv(app_id: Identifier, request: Request,
                                     actor: Annotated[str, Depends(writer)]):
        items = application_csv_items(app_id, await request.body())
        result = await run_in_threadpool(store.ingest_batch, items, actor, evaluate, row_offset=2)
        return {"app_id": app_id, "items": result}

    @app.get("/api/applications/{app_id}/report")
    def application_report(app_id: Identifier, actor: Annotated[str, Depends(role)],
                           profile_id: Identifier | None = None,
                           start: Annotated[str | None, Query(max_length=48)] = None,
                           end: Annotated[str | None, Query(max_length=48)] = None):
        report = store.application_report(app_id, profile_id=profile_id, start=start, end=end)
        return JSONResponse(report, headers={
            "Content-Disposition": f'attachment; filename="{app_id}-report.json"'
        })

    @app.get("/api/learning/catalog")
    def get_learning_catalog(actor: Annotated[str, Depends(role)]):
        from .learning import learning_catalog
        return {"applications": learning_catalog(), "report_version": "recognition-learning-1"}

    @app.get("/api/applications/{app_id}/learning-report")
    def learning_report(app_id: Identifier, actor: Annotated[str, Depends(role)],
                        profile_id: Identifier | None = None,
                        learning_rate: Annotated[str, Query(min_length=1, max_length=32)] = "0.2",
                        min_history: Annotated[int, Query(ge=0, le=1000)] = 5):
        report = store.learning_report(app_id, profile_id=profile_id,
                                       learning_rate=learning_rate, min_history=min_history)
        return JSONResponse(report, headers={
            "Content-Disposition": f'attachment; filename="{app_id}-learning.json"'
        })

    @app.post("/api/applications/{app_id}/learning-preview")
    def learning_preview(app_id: Identifier, payload: LearningPreviewInput,
                         actor: Annotated[str, Depends(role)]):
        return store.learning_preview(app_id, **payload.model_dump())

    @app.post("/api/applications/{app_id}/prospective-preview")
    def prospective_preview(app_id: Identifier, payload: ProspectivePreviewInput,
                            actor: Annotated[str, Depends(role)]):
        return store.prospective_preview(app_id, payload.model_dump(exclude_none=True))

    @app.post("/api/applications/{app_id}/predictions")
    def register_prediction(app_id: Identifier, payload: ProspectiveRegistrationInput,
                            actor: Annotated[str, Depends(writer)],
                            idempotency_key: Annotated[str, Header(min_length=1, max_length=120,
                                pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]):
        result = store.register_prediction(app_id, payload.model_dump(exclude_none=True),
                                           idempotency_key, actor)
        return JSONResponse(result, status_code=200 if result["replayed"] else 201)

    @app.post("/api/predictions/{prediction_id}/outcome")
    def complete_prediction(prediction_id: Identifier, payload: ProspectiveOutcomeInput,
                            actor: Annotated[str, Depends(writer)],
                            idempotency_key: Annotated[str, Header(min_length=1, max_length=120,
                                pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]):
        result = store.complete_prediction(prediction_id, payload.model_dump(), idempotency_key, actor)
        return JSONResponse(result, status_code=200 if result["replayed"] else 201)

    @app.get("/api/applications/{app_id}/prospective-report")
    def prospective_report(app_id: Identifier, actor: Annotated[str, Depends(role)],
                           profile_id: Identifier | None = None,
                           data_mode: Literal["synthetic", "field"] | None = None):
        result = store.prospective_report(app_id, profile_id=profile_id, data_mode=data_mode)
        return JSONResponse(result, headers={
            "Content-Disposition": f'attachment; filename="{app_id}-prospective.json"'
        })

    @app.get("/api/profiles")
    def profiles(actor: Annotated[str, Depends(role)]):
        return {"items": store.list_profiles()}

    @app.post("/api/profiles", status_code=201)
    def add_profile(payload: ProfileInput, actor: Annotated[str, Depends(admin)]):
        record = payload.model_dump()
        record["policy"] = validate_policy(record["app_id"], record["policy"])
        return store.add_profile(record, actor)

    @app.get("/api/sources")
    def sources(actor: Annotated[str, Depends(role)]):
        return {"items": store.list_sources()}

    @app.post("/api/sources", status_code=201)
    def add_source(payload: SourceInput, actor: Annotated[str, Depends(admin)]):
        return store.add_source(payload.model_dump(), actor)

    @app.get("/api/pilots")
    def pilots(actor: Annotated[str, Depends(role)]):
        return {"items": store.list_pilots()}

    @app.post("/api/pilots", status_code=201)
    def add_pilot(payload: PilotInput, actor: Annotated[str, Depends(admin)]):
        return store.add_pilot(payload.model_dump(), actor)

    @app.get("/api/pilots/{pilot_id}")
    def pilot(pilot_id: Identifier, actor: Annotated[str, Depends(role)]):
        return store.get_pilot(pilot_id)

    @app.get("/api/pilots/{pilot_id}/report")
    def pilot_report(pilot_id: Identifier, actor: Annotated[str, Depends(role)]):
        return JSONResponse(store.pilot_report(pilot_id), headers={
            "Content-Disposition": 'attachment; filename="grid-pilot-report.json"'
        })

    @app.post("/api/pilots/{pilot_id}/import/csv")
    async def import_pilot_csv(pilot_id: Identifier, request: Request,
                               actor: Annotated[str, Depends(writer)]):
        plan = await run_in_threadpool(store.get_pilot, pilot_id)
        items = parse_grid_csv(await request.body(), plan)
        try:
            parsed = BatchInput.model_validate({"items": items})
            clean = [item.model_dump(exclude_none=True) for item in parsed.items]
        except (ValueError, ModelValidationError):
            raise HTTPException(422, detail="Invalid pilot CSV: use the documented columns and bounded input values.") from None
        result = await run_in_threadpool(store.ingest_pilot_batch, pilot_id, clean, actor, evaluate)
        return {"items": result}

    @app.get("/api/records")
    def records(actor: Annotated[str, Depends(role)], limit: Annotated[int, Query(ge=1, le=100)] = 50,
                offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
                app_id: Identifier | None = None,
                status: Literal["accepted", "needs_review", "insufficient_evidence"] | None = None,
                subject: Identifier | None = None):
        return store.list_records(limit=limit, offset=offset, app_id=app_id, status=status, subject=subject)

    @app.get("/api/records/{record_id}")
    def record(record_id: Identifier, actor: Annotated[str, Depends(role)]):
        return store.get_record(record_id)

    @app.post("/api/records")
    def add_record(payload: RecordInput, actor: Annotated[str, Depends(writer)],
                   idempotency_key: Annotated[str, Header(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")]):
        result = store.ingest(payload.model_dump(exclude_none=True), idempotency_key, actor, evaluate)
        return JSONResponse(result, status_code=200 if result["replayed"] else 201)

    @app.post("/api/batch")
    def batch(payload: BatchInput, actor: Annotated[str, Depends(writer)]):
        items = [item.model_dump(exclude_none=True) for item in payload.items]
        return {"items": store.ingest_batch(items, actor, evaluate)}

    @app.post("/api/import/csv")
    async def import_csv(request: Request, actor: Annotated[str, Depends(writer)]):
        try:
            raw = (await request.body()).decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(raw, newline=""))
            required = {"request_id", "app_id", "profile_id", "subject", "occurred_at", "sources_json", "inputs_json"}
            columns = reader.fieldnames or []
            if len(set(columns)) != len(columns) or not required <= set(columns) or set(columns) - required - {"supersedes"}:
                raise ValueError("columns")
            items = []
            for row in reader:
                if len(items) >= 100 or None in row or any(value is None for value in row.values()):
                    raise ValueError("row")
                payload = {key: row[key] for key in ("app_id", "profile_id", "subject", "occurred_at")}
                payload["sources"] = _strict_json(row["sources_json"])
                payload["inputs"] = _strict_json(row["inputs_json"])
                if row.get("supersedes"):
                    payload["supersedes"] = row["supersedes"]
                items.append({"request_id": row["request_id"], "payload": payload})
            parsed = BatchInput.model_validate({"items": items})
            clean = [item.model_dump(exclude_none=True) for item in parsed.items]
            _json(clean)
        except (ValueError, UnicodeError, csv.Error, ModelValidationError, RecursionError):
            raise HTTPException(422, detail="Invalid CSV: use the documented columns and at most 100 complete rows.")
        result = await run_in_threadpool(store.ingest_batch, clean, actor, evaluate)
        return {"items": result}

    @app.post("/api/records/{record_id}/review", status_code=201)
    def review(record_id: Identifier, payload: ReviewInput, actor: Annotated[str, Depends(writer)]):
        return store.review_record(record_id, payload.decision, payload.note, actor)

    @app.get("/api/summary")
    def summary(actor: Annotated[str, Depends(role)]):
        return store.summary()

    @app.get("/api/audit")
    def audit(actor: Annotated[str, Depends(role)]):
        result = store.verify()
        return JSONResponse(result, status_code=200 if result["ok"] else 503)

    @app.get("/api/export")
    def export(actor: Annotated[str, Depends(admin)]):
        checkpoint = store.verify()
        if not checkpoint["ok"]:
            raise HTTPException(503, detail="Stored evidence integrity failed.")
        if checkpoint["count"] > settings.export_event_limit:
            raise HTTPException(413, detail="Use the offline export command for this database size.")
        return JSONResponse(store.export(), headers={"Content-Disposition": 'attachment; filename="recognition-evidence.json"'})

    @app.get("/api/openapi.json", include_in_schema=False)
    def schema(actor: Annotated[str, Depends(role)]):
        return app.openapi()

    static = Path(__file__).with_name("static")
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(static / "index.html")

    return app
