# AI-Based Project Report Reviewer

This repository contains the fast-track implementation of an in-memory PDF/DOCX
project-report reviewer. The first version uploads a report, parses it, runs
baseline core checks, and returns a quality score and issue list.

## First-month scope

- PDF and DOCX parsing
- Text, table, and caption extraction
- Required-section checks
- Basic language checks
- Abstract-number consistency checks
- Citation-reference checks
- DOI format and Crossref metadata verification
- Crossref and Semantic Scholar citation evidence
- Wikipedia and Crossref multi-source fact evidence
- Department template profiles and page-limit checks
- File-signature and MIME upload validation
- Issue workflow with open, fixed, and dismissed states
- Classification metrics for academic evaluation
- Calibrated section-level AI-use likelihood with optional provider API
- Weighted, explainable 100-point report-quality rubric
- Baseline claim extraction
- Retrieval-backed claim verification
- NLI-based supported/contradicted/unverifiable verdicts
- LanguageTool grammar and spelling checks
- Page-aware issue locations
- Heuristic AI-use assessment
- Abstract-versus-results comparison
- Viva question generation
- Quality score and severity ordering
- FastAPI review endpoint
- Fast review mode with optional deep verification
- Background review jobs with live progress and cancellation
- PDF review export
- Responsive ReportCheck web interface
- Scrollable PDF/DOCX page viewer with issue highlighting
- In-memory split-screen PDF viewer with no browser-persistent storage
- Docker and Docker Compose setup

Fact verification retrieves Wikipedia evidence and uses an optional NLI model
to classify it. If the model cannot load, the response records the failure and
falls back to the lexical method. The AI-use assessment is a heuristic estimate,
not proof of AI authorship.

## Setup

```powershell
python -m pip install -r requirements.txt
```

Fast mode returns the local report immediately. Deep mode enables LanguageTool,
Wikipedia evidence retrieval, Crossref verification and NLI classification.
LanguageTool requires Java. Set `LANGUAGE_TOOL_ENABLED=false` for offline
testing. Set `NLI_ENABLED=false` to disable model loading; the default model
can be changed with `NLI_MODEL`.

## Run the API

```powershell
python -m uvicorn project_reviewer.api:app --reload
```

Open `http://localhost:8000/docs` for the interactive API.

## Run the website

Start the application:

```powershell
python -m uvicorn project_reviewer.api:app --reload
```

Open `http://localhost:8000` for the ReportCheck website.

The website uses `/api/review/async` to show live parsing, checking, scoring,
and finalization progress. The current job can be cancelled from the progress
panel.

Fast mode performs local checks. Deep mode enables LanguageTool, NLI,
Wikipedia/Crossref fact evidence, and Crossref/Semantic Scholar citation
verification. The template selector supports general and academic profiles.

AI-use scoring uses a calibrated local heuristic by default. Set
`AI_DETECTION_API_URL` and optionally `AI_DETECTION_API_KEY` to use an external
provider. Provider failures fall back to the local method and are recorded.

After a review, choose **View report pages** to open the inline split-screen
viewer. The uploaded file and result remain in the current browser tab only;
they are not written to IndexedDB or server storage.

The original Streamlit interface remains available with:

```powershell
python -m streamlit run streamlit_app.py
```

## Test

```powershell
python -m pytest -q
```

## Run with Docker

```powershell
docker compose up --build
```

Open:

- API docs: `http://localhost:8000/docs`
- Streamlit UI: `http://localhost:8501`

## Deploy to Render

The repository includes a Render Blueprint. Open the
[Render deploy page](https://render.com/deploy?repo=https://github.com/amarnathMB07/810423243013)
and choose **Apply**. The deployment uses the minimal production dependency
file and disables optional LanguageTool/NLI downloads by default.

## Privacy

Uploads are read into memory and are not written to disk or stored by the
application.
