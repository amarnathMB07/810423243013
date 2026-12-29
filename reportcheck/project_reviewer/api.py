import re
import os
import zipfile
import subprocess
import tempfile
import shutil
import csv
import io
import json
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
from project_reviewer.extras import (
    check_abstract_vs_results,
    generate_viva_answers,
    generate_viva_questions,
)
from project_reviewer.fact_verification import (
    crossref_claim_search,
    fact_verification_to_issues,
    verify_claims,
    wikipedia_search,
)
from project_reviewer.models import ParsedDocument, ReviewResult
from project_reviewer.rag import answer_report_question
from project_reviewer.job_store import get_job, set_job, update_job
from project_reviewer.history_store import get_history, list_history, save_history
from project_reviewer.auth import current_user, login, register
from project_reviewer.comparison import compare_reviews
from project_reviewer.table_analysis import analyze_tables
from project_reviewer.figure_analysis import analyze_figures
from project_reviewer.numeric_analysis import analyze_numeric_units
from project_reviewer.citation_verification import citation_reference_mapping
from project_reviewer.feedback_store import list_feedback, save_feedback
from project_reviewer.malware import scan_file
from project_reviewer.annotation_store import list_annotations, save_annotation
from project_reviewer.share_store import create_share, get_shared_history
from project_reviewer.monitoring import init_monitoring
from project_reviewer.audit import write_audit
from project_reviewer.security import rate_limit_allowed
from project_reviewer.template_rules import register_custom_template
from project_reviewer.evaluation import classification_metrics
from project_reviewer.similarity import similarity_score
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
    init_monitoring()
    app = FastAPI(
        title="AI-Based Project Report Reviewer",
        version="0.2.0",
        description="In-memory review of PDF and DOCX project reports.",
    )

    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")

    @app.middleware("http")
    async def security_middleware(request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        if request.url.path.startswith("/api") and not rate_limit_allowed(client_ip):
            return Response(
                content='{"detail":"Rate limit exceeded."}',
                status_code=429,
                media_type="application/json",
            )
        response = await call_next(request)
        write_audit(
            "http_request",
            {
                "path": request.url.path,
                "method": request.method,
                "status": response.status_code,
                "client": client_ip,
            },
        )
        return response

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

        malware_safe, malware_message = scan_file(file_bytes, file.filename)
        if not malware_safe:
            raise HTTPException(status_code=400, detail=malware_message)

    @app.post("/api/review/async", status_code=202)
    async def start_review_job(
        background_tasks: BackgroundTasks,
        file: UploadFile = File(...),
        mode: str = "fast",
        template_profile: str = "general",
        ai_declaration: str = "unknown",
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
            ai_declaration,
        )
        return {"job_id": job_id, "status": "queued"}

    @app.get("/api/review/job/{job_id}")
    def review_job_status(job_id: str) -> dict:
        job = get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Review job not found.")
        return {key: value for key, value in job.items() if key != "cancelled"}

    @app.get("/api/history")
    def history(limit: int = 20) -> dict:
        return {"items": list_history(limit)}

    @app.post("/api/auth/register")
    def auth_register(request: dict[str, Any] = Body(...)) -> dict:
        try:
            return register(
                str(request.get("username", "")),
                str(request.get("password", "")),
                str(request.get("role", "student")),
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post("/api/auth/login")
    def auth_login(request: dict[str, Any] = Body(...)) -> dict:
        try:
            return login(
                str(request.get("username", "")),
                str(request.get("password", "")),
            )
        except ValueError as error:
            raise HTTPException(status_code=401, detail=str(error)) from error

    @app.get("/api/auth/me")
    def auth_me(token: str = "") -> dict:
        user = current_user(token)
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid session.")
        return user

    @app.get("/api/history/{history_id}")
    def history_result(history_id: str) -> dict:
        result = get_history(history_id)
        if result is None:
            raise HTTPException(status_code=404, detail="History item not found.")
        return result

    @app.post("/api/share")
    def create_share_link(request: dict[str, Any] = Body(...)) -> dict:
        history_id = str(request.get("history_id", ""))
        if not history_id:
            raise HTTPException(status_code=400, detail="History ID is required.")
        token = create_share(history_id)
        return {"share_token": token, "url": f"/shared/{token}"}

    @app.get("/api/shared/{token}")
    def shared_result(token: str) -> dict:
        history_id = get_shared_history(token)
        if history_id is None:
            raise HTTPException(status_code=404, detail="Share link not found.")
        result = get_history(history_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Shared review not found.")
        return result

    @app.post("/api/annotations")
    def annotations(request: dict[str, Any] = Body(...)) -> dict:
        history_id = str(request.get("history_id", ""))
        issue_id = int(request.get("issue_id", 0))
        comment = str(request.get("comment", "")).strip()
        if not history_id or not comment:
            raise HTTPException(
                status_code=400,
                detail="History ID and comment are required.",
            )
        save_annotation(history_id, issue_id, comment)
        return {"status": "saved"}

    @app.get("/api/annotations/{history_id}")
    def annotation_list(history_id: str) -> dict:
        return {"items": list_annotations(history_id)}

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

    @app.post("/api/export/json")
    def export_json(review: dict[str, Any] = Body(...)) -> Response:
        return Response(
            content=json.dumps(review, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": 'attachment; filename="report-review.json"',
            },
        )

    @app.post("/api/export/csv")
    def export_csv(review: dict[str, Any] = Body(...)) -> Response:
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "severity",
                "module",
                "title",
                "description",
                "suggestion",
                "page_number",
                "status",
            ],
        )
        writer.writeheader()
        for issue in review.get("issues", []):
            writer.writerow({
                "severity": issue.get("severity", ""),
                "module": issue.get("module", ""),
                "title": issue.get("title", ""),
                "description": issue.get("description", ""),
                "suggestion": issue.get("suggestion", ""),
                "page_number": issue.get("page_number", ""),
                "status": issue.get("status", "open"),
            })
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="report-review.csv"',
            },
        )

    @app.post("/api/chat")
    def chat_with_report(request: dict[str, Any] = Body(...)) -> dict:
        question = str(request.get("question", "")).strip()
        report_text = str(request.get("report_text", "")).strip()
        pages = request.get("pages", [])
        if not question:
            raise HTTPException(status_code=400, detail="A question is required.")
        if not report_text:
            raise HTTPException(status_code=400, detail="Report text is required.")
        return answer_report_question(
            report_text,
            question,
            pages=[str(page) for page in pages] if pages else None,
        )

    @app.post("/api/compare")
    def compare_report_versions(request: dict[str, Any] = Body(...)) -> dict:
        old = request.get("old")
        new = request.get("new")
        if not isinstance(old, dict) or not isinstance(new, dict):
            raise HTTPException(
                status_code=400,
                detail="Both old and new review results are required.",
            )
        return compare_reviews(old, new)

    @app.post("/api/evaluation/metrics")
    def evaluation_metrics(request: dict[str, Any] = Body(...)) -> dict:
        predicted = request.get("predicted", [])
        expected = request.get("expected", [])
        if not isinstance(predicted, list) or not isinstance(expected, list):
            raise HTTPException(
                status_code=400,
                detail="Predicted and expected must be lists.",
            )
        try:
            return classification_metrics(
                [str(value) for value in predicted],
                [str(value) for value in expected],
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post("/api/template/custom")
    def custom_template(request: dict[str, Any] = Body(...)) -> dict:
        name = str(request.get("name", "")).strip()
        sections = request.get("required_sections", [])
        min_pages = int(request.get("min_pages", 10))
        max_pages = int(request.get("max_pages", 100))
        if not name or not isinstance(sections, list):
            raise HTTPException(
                status_code=400,
                detail="Template name and required_sections are required.",
            )
        register_custom_template(
            name,
            [str(section) for section in sections],
            min_pages,
            max_pages,
        )
        return {"template_profile": name, "status": "registered"}

    @app.post("/api/similarity")
    def similarity(request: dict[str, Any] = Body(...)) -> dict:
        text_a = str(request.get("text_a", "")).strip()
        text_b = str(request.get("text_b", "")).strip()
        if not text_a or not text_b:
            raise HTTPException(
                status_code=400,
                detail="Both text_a and text_b are required.",
            )
        return similarity_score(text_a, text_b)

    @app.post("/api/citation-mapping")
    def citation_mapping(request: dict[str, Any] = Body(...)) -> dict:
        report_text = str(request.get("report_text", "")).strip()
        if not report_text:
            raise HTTPException(status_code=400, detail="Report text is required.")
        parsed = ParsedDocument(
            filename="report",
            file_type="text",
            text=report_text,
        )
        return citation_reference_mapping(parsed)

    @app.post("/api/feedback")
    def feedback(request: dict[str, Any] = Body(...)) -> dict:
        issue_id = str(request.get("issue_id", ""))
        feedback_value = str(request.get("feedback", ""))
        comment = str(request.get("comment", ""))
        if not issue_id or feedback_value not in {
            "correct",
            "false_positive",
            "useful",
            "incorrect_severity",
        }:
            raise HTTPException(status_code=400, detail="Valid feedback is required.")
        save_feedback(issue_id, feedback_value, comment)
        return {"status": "saved"}

    @app.get("/api/feedback")
    def feedback_list(limit: int = 100) -> dict:
        return {"items": list_feedback(limit)}

    @app.post("/api/slides")
    def slide_outline(request: dict[str, Any] = Body(...)) -> dict:
        report_text = str(request.get("report_text", "")).strip()
        if not report_text:
            raise HTTPException(status_code=400, detail="Report text is required.")
        sections = [
            "Title and project problem",
            "Objectives",
            "Existing system / literature",
            "Methodology",
            "System architecture",
            "Implementation",
            "Results",
            "Limitations",
            "Conclusion and future work",
        ]
        return {
            "slides": [
                {"slide": index, "title": title, "source": "report"}
                for index, title in enumerate(sections, start=1)
            ],
            "note": "Slide outline generated from the report structure.",
        }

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
    ai_declaration: str = "unknown",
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
    issues.extend(analyze_tables(parsed))
    issues.extend(analyze_figures(parsed))
    issues.extend(analyze_numeric_units(parsed))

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
            f"Student AI-use declaration: {ai_declaration}.",
        ],
        fact_verification=fact_verification,
        citation_verification=citation_verification,
        ai_use_assessment=assess_ai_use(parsed.text),
        abstract_vs_results=check_abstract_vs_results(parsed),
        viva_questions=generate_viva_questions(parsed),
        viva_answers=generate_viva_answers(parsed),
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
    ai_declaration: str,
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
            ai_declaration,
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
        save_history(
            job_id,
            filename,
            result,
        )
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
