import re
import os
import zipfile
import subprocess
import tempfile
import shutil
from uuid import uuid4
from typing import Any

from pathlib import Path

from fastapi import BackgroundTasks, Body, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from project_reviewer.authorship import assess_ai_use
from project_reviewer.checkers import run_core_checks
from project_reviewer.citation_verification import (
    citation_verification_to_issues,
    crossref_lookup,
    semantic_scholar_lookup,
    verify_citations,
)
from project_reviewer.extras import check_abstract_vs_results, generate_viva_questions
from project_reviewer.fact_verification import (
    crossref_claim_search,
    fact_verification_to_issues,
    verify_claims,
    wikipedia_search,
)
from project_reviewer.models import ReviewResult
from project_reviewer.job_store import get_job, set_job, update_job
from project_reviewer.nli import classify_claim
from project_reviewer.parser import SUPPORTED_EXTENSIONS, parse_document, validate_upload
from project_reviewer.pdf_export import create_review_pdf
from project_reviewer.scoring import (
    calculate_quality_breakdown,
    calculate_quality_score,
    severity_counts,
)


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class ReviewCancelled(Exception):
    pass


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI-Based Project Report Reviewer",
        version="0.2.0",
        description="In-memory review of PDF and DOCX project reports.",
    )

    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")

    @app.get("/")
    def home() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/review")
    async def review_report(
        file: UploadFile = File(...),
        mode: str = "fast",
        template_profile: str = "general",
    ) -> dict:
        if not file.filename:
            raise HTTPException(status_code=400, detail="A filename is required.")

        mode = mode.lower()
        if mode not in {"fast", "deep"}:
            raise HTTPException(
                status_code=400,
                detail="Mode must be either 'fast' or 'deep'.",
            )

        extension = "." + file.filename.rsplit(".", 1)[-1].lower()
        if extension not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Upload a PDF or DOCX file.",
            )

        file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="The uploaded file exceeds the 20 MB limit.",
            )

        try:
            validate_upload(file_bytes, file.filename, file.content_type or "")
            return _build_review(
                file_bytes,
                file.filename,
                mode,
                template_profile,
            )
        except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post("/api/review/async", status_code=202)
    async def start_review_job(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        mode: str = "fast",
        template_profile: str = "general",
    ) -> dict:
        mode = mode.lower()
        if mode not in {"fast", "deep"}:
            raise HTTPException(
                status_code=400,
                detail="Mode must be either 'fast' or 'deep'.",
            )
        if not file.filename:
            raise HTTPException(status_code=400, detail="A filename is required.")

        extension = "." + file.filename.rsplit(".", 1)[-1].lower()
        if extension not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Upload a PDF or DOCX file.",
            )

        file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="The uploaded file exceeds the 20 MB limit.",
            )

        try:
            validate_upload(file_bytes, file.filename, file.content_type or "")
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        job_id = str(uuid4())
        set_job(job_id, {
            "status": "queued",
            "stage": "Queued",
            "progress": 0,
            "result": None,
            "error": None,
        })
        background_tasks.add_task(
            _run_review_job,
            job_id,
            file_bytes,
            file.filename,
            mode,
            template_profile,
        )
        return {"job_id": job_id, "status": "queued"}

    @app.get("/api/review/job/{job_id}")
    def review_job_status(job_id: str) -> dict:
        job = get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Review job not found.")
        return {key: value for key, value in job.items() if key != "cancelled"}

    @app.delete("/api/review/job/{job_id}")
    def cancel_review_job(job_id: str) -> dict:
        job = get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Review job not found.")
        if job["status"] in {"completed", "failed"}:
            return {"job_id": job_id, "status": job["status"]}
        update_job(job_id, {
            "status": "cancelled",
            "stage": "Cancelled",
            "progress": 0,
            "cancelled": True,
        })
        return {"job_id": job_id, "status": "cancelled"}

    @app.post("/api/export/pdf")
    def export_pdf(review: dict[str, Any] = Body(...)) -> Response:
        try:
            pdf_bytes = create_review_pdf(review)
        except (KeyError, TypeError, ValueError) as error:
            raise HTTPException(
                status_code=400,
                detail=f"Could not generate PDF: {error}",
            ) from error
        filename = str(review.get("filename", "review"))
        safe_filename = re.sub(r"[^\w.-]", "_", filename).replace(".", "_")
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_filename}-review.pdf"',
            },
        )

    @app.post("/api/convert/docx")
    async def convert_docx(file: UploadFile = File(...)) -> Response:
        if not file.filename or not file.filename.lower().endswith(".docx"):
            raise HTTPException(status_code=400, detail="A DOCX file is required.")
        file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="The file exceeds 20 MB.")
        try:
            validate_upload(file_bytes, file.filename, file.content_type or "")
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        libreoffice = shutil.which("libreoffice") or shutil.which("soffice")
        if not libreoffice:
            raise HTTPException(
                status_code=503,
                detail="DOCX conversion is unavailable on this server.",
            )
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / file.filename
            source.write_bytes(file_bytes)
            completed = subprocess.run(
                [
                    libreoffice,
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    directory,
                    str(source),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if completed.returncode != 0:
                raise HTTPException(
                    status_code=500,
                    detail=f"DOCX conversion failed: {completed.stderr}",
                )
            converted = source.with_suffix(".pdf")
            if not converted.exists():
                raise HTTPException(
                    status_code=500,
                    detail="DOCX conversion did not produce a PDF.",
                )
            return Response(
                content=converted.read_bytes(),
                media_type="application/pdf",
            )

    return app


app = create_app()


def _build_review(
    file_bytes: bytes,
    filename: str,
    mode: str,
    template_profile: str = "general",
    progress_callback=None,
) -> dict:
    def update(stage: str, progress: int) -> None:
        if progress_callback:
            progress_callback(stage, progress)

    update("Parsing report", 15)
    try:
        parsed = parse_document(file_bytes, filename)
    except (ValueError, OSError, RuntimeError, zipfile.BadZipFile) as error:
        raise error

    deep = mode == "deep"
    update("Checking structure and language", 35)
    issues = run_core_checks(
        parsed,
        use_language_tool=True,
        template_profile=template_profile,
    )

    update("Checking citations", 55)
    citation_verification = verify_citations(
        parsed,
        online=deep,
        lookup_fns=[crossref_lookup, semantic_scholar_lookup],
    )
    issues.extend(citation_verification_to_issues(citation_verification))

    update("Checking factual claims", 70)
    nli_fn = (
        classify_claim
        if deep
        and os.getenv("NLI_ENABLED", "true").lower() in {"1", "true", "yes"}
        else None
    )
    fact_verification = (
        verify_claims(
            parsed.text,
            nli_fn=nli_fn,
            parsed=parsed,
            search_fns=[wikipedia_search, crossref_claim_search],
        )
        if deep
        else _fast_fact_verification(parsed)
    )
    issues.extend(fact_verification_to_issues(fact_verification))

    update("Calculating score and extras", 88)
    result = ReviewResult(
        filename=parsed.filename,
        file_type=parsed.file_type,
        quality_score=calculate_quality_score(issues),
        issue_count=len(issues),
        issues=issues,
        parsed=parsed,
        notes=[
            "Uploads are processed in memory and are not stored.",
            "Fast mode gives a local report immediately; deep mode enables "
            "LanguageTool, NLI and external evidence lookups.",
            "Fact verification retrieves Wikipedia evidence and uses an NLI model "
            "when enabled. Fallback status is included in each verdict.",
            "Citation verification checks DOI format and Crossref metadata.",
            "AI-use assessment is heuristic and must not be treated as proof.",
        ],
        fact_verification=fact_verification,
        citation_verification=citation_verification,
        ai_use_assessment=assess_ai_use(parsed.text),
        abstract_vs_results=check_abstract_vs_results(parsed),
        viva_questions=generate_viva_questions(parsed),
        severity_counts=severity_counts(issues),
        quality_breakdown=calculate_quality_breakdown(issues),
    )
    update("Finalizing report", 100)
    return result.to_dict()


def _run_review_job(
    job_id: str,
    file_bytes: bytes,
    filename: str,
    mode: str,
    template_profile: str,
) -> None:
    job = get_job(job_id) or {}

    def update(stage: str, progress: int) -> None:
        if (get_job(job_id) or {}).get("cancelled"):
            raise ReviewCancelled()
        update_job(job_id, {
            "status": "running",
            "stage": stage,
            "progress": progress,
        })

    try:
        update_job(job_id, {
            "status": "running",
            "stage": "Starting",
            "progress": 5,
        })
        result = _build_review(
            file_bytes,
            filename,
            mode,
            template_profile,
            update,
        )
        if (get_job(job_id) or {}).get("cancelled"):
            return
        update_job(job_id, {
            "status": "completed",
            "stage": "Complete",
            "progress": 100,
            "result": result,
        })
    except ReviewCancelled:
        update_job(job_id, {
            "status": "cancelled",
            "stage": "Cancelled",
            "progress": 0,
        })
    except Exception as error:
        update_job(job_id, {
            "status": "failed",
            "stage": "Failed",
            "progress": 0,
            "error": str(error),
        })


def _fast_fact_verification(parsed) -> list:
    from project_reviewer.fact_verification import extract_claims
    from project_reviewer.models import ClaimVerdict
    from project_reviewer.parser import locate_text

    verdicts = []
    for claim in extract_claims(parsed.text):
        location = locate_text(parsed, claim)
        verdicts.append(
            ClaimVerdict(
                claim=claim,
                label="unverifiable",
                confidence=0.2,
                error="Deep fact verification was not requested.",
                method="fast_local",
                page_number=location[0],
                excerpt=location[1],
                start_offset=location[2],
                end_offset=location[3],
            )
        )
    return verdicts
