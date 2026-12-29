const fileInput = document.querySelector("#report-file");
const dropZone = document.querySelector("#drop-zone");
const reviewButton = document.querySelector("#review-button");
const uploadStatus = document.querySelector("#upload-status");
const reviewResult = document.querySelector("#review-result");
const issueList = document.querySelector("#issue-list");
const downloadButton = document.querySelector("#download-button");
const downloadJson = document.querySelector("#download-json");
const downloadCsv = document.querySelector("#download-csv");
const viewerButton = document.querySelector("#viewer-button");
const deepCheck = document.querySelector("#deep-check");
const templateProfile = document.querySelector("#template-profile");
const aiDeclaration = document.querySelector("#ai-declaration");
const reviewProgress = document.querySelector("#review-progress");
const progressStage = document.querySelector("#progress-stage");
const progressPercent = document.querySelector("#progress-percent");
const progressBar = document.querySelector("#progress-bar");
const progressTrack = document.querySelector(".progress-track");
const cancelReviewButton = document.querySelector("#cancel-review");
const moduleTabs = document.querySelector("#module-tabs");
const severityFilters = document.querySelector("#severity-filters");
const chatQuestion = document.querySelector("#chat-question");
const chatSend = document.querySelector("#chat-send");
const chatHistory = document.querySelector("#chat-history");
const historyRefresh = document.querySelector("#history-refresh");
const historyList = document.querySelector("#history-list");
const oldReviewFile = document.querySelector("#old-review-file");
const newReviewFile = document.querySelector("#new-review-file");
const compareRevisions = document.querySelector("#compare-revisions");
const comparisonResult = document.querySelector("#comparison-result");
const predictedLabels = document.querySelector("#predicted-labels");
const expectedLabels = document.querySelector("#expected-labels");
const calculateMetrics = document.querySelector("#calculate-metrics");
const evaluationResult = document.querySelector("#evaluation-result");
const saveStudy = document.querySelector("#save-study");
const studyResult = document.querySelector("#study-result");
const templateRegister = document.querySelector("#template-register");
const templateResult = document.querySelector("#template-result");
const generateSlides = document.querySelector("#generate-slides");
const slideResult = document.querySelector("#slide-result");
const facultyRefresh = document.querySelector("#faculty-refresh");
const facultyFeedbackList = document.querySelector("#faculty-feedback-list");
const annotationSave = document.querySelector("#annotation-save");
const annotationResult = document.querySelector("#annotation-result");
const createShare = document.querySelector("#create-share");
const shareResult = document.querySelector("#share-result");

let selectedFile = null;
let latestResult = null;
let activeModule = "all";
let activeSeverities = new Set(["critical", "high", "medium", "low"]);
let activeReviewJobId = null;
let reviewPollTimer = null;

function downloadStructured(format) {
  if (!latestResult) return;
  fetch(`/api/export/${format}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(latestResult),
  }).then(async (response) => {
    if (!response.ok) return;
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `report-review.${format}`;
    link.click();
    URL.revokeObjectURL(url);
  });
}

async function chatWithReport() {
  const question = chatQuestion.value.trim();
  if (!question || !latestResult) return;
  chatSend.disabled = true;
  chatHistory.innerHTML +=
    `<div class="chat-message user"><b>You:</b> ${escapeHtml(question)}</div>`;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        report_text: latestResult.parsed.text,
        pages: latestResult.parsed.pages,
      }),
    });
    const answer = await response.json();
    if (!response.ok) throw new Error(answer.detail || "Chat failed.");
    chatHistory.innerHTML +=
      `<div class="chat-message assistant"><b>ReportCheck:</b> ${escapeHtml(answer.answer)} ` +
      `${answer.source_page ? `<span>Source: page ${answer.source_page}</span>` : ""}</div>`;
  } catch (error) {
    chatHistory.innerHTML +=
      `<div class="chat-message assistant"><b>Error:</b> ${escapeHtml(error.message)}</div>`;
  } finally {
    chatQuestion.value = "";
    chatSend.disabled = false;
    chatHistory.scrollTop = chatHistory.scrollHeight;
  }
}

async function loadHistory() {
  try {
    const response = await fetch("/api/history");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "History failed.");
    historyList.replaceChildren();
    data.items.forEach((item) => {
      const row = document.createElement("div");
      row.className = "history-row";
      row.innerHTML =
        `<strong>${escapeHtml(item.filename)}</strong>` +
        `<span>${escapeHtml(item.created_at)}</span>` +
        `<button type="button">Open review</button>`;
      row.querySelector("button").addEventListener("click", async () => {
        const detail = await fetch(`/api/history/${item.history_id}`);
        const result = await detail.json();
        if (!detail.ok) return;
        latestResult = result;
        renderResult(result);
      });
      historyList.append(row);
    });
  } catch (error) {
    historyList.textContent = error.message;
  }
}

async function compareRevisionFiles() {
  if (!oldReviewFile.files[0] || !newReviewFile.files[0]) return;
  comparisonResult.textContent = "Reviewing both reports...";
  const reviewFile = async (file) => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch("/api/review?mode=fast", {
      method: "POST",
      body: form,
    });
    if (!response.ok) throw new Error("A report could not be reviewed.");
    return response.json();
  };
  try {
    const [oldResult, newResult] = await Promise.all([
      reviewFile(oldReviewFile.files[0]),
      reviewFile(newReviewFile.files[0]),
    ]);
    const response = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ old: oldResult, new: newResult }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Comparison failed.");
    comparisonResult.innerHTML =
      `<b>Quality change:</b> ${result.quality_change}<br>` +
      `<b>Resolved:</b> ${result.resolved_count}<br>` +
      `<b>Introduced:</b> ${result.introduced_count}<br>` +
      `<b>Unchanged:</b> ${result.unchanged_count}`;
  } catch (error) {
    comparisonResult.textContent = error.message;
  }
}

async function calculateEvaluationMetrics() {
  const predicted = predictedLabels.value.split(",").map((value) => value.trim()).filter(Boolean);
  const expected = expectedLabels.value.split(",").map((value) => value.trim()).filter(Boolean);
  try {
    const response = await fetch("/api/evaluation/metrics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ predicted, expected }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Metrics failed.");
    evaluationResult.innerHTML =
      `<b>Macro-F1:</b> ${result.macro_f1.toFixed(3)}<br>` +
      Object.entries(result)
        .filter(([key]) => key !== "macro_f1")
        .map(([key, value]) => `${key}: ${value.toFixed(3)}`)
        .join("<br>");
  } catch (error) {
    evaluationResult.textContent = error.message;
  }
}

function saveUserStudyResponse() {
  const response = {
    usefulness: Number(document.querySelector("#study-usefulness").value),
    time_saved_minutes: Number(document.querySelector("#study-time").value),
    false_positive_count: Number(document.querySelector("#study-false-positive").value),
    saved_at: new Date().toISOString(),
  };
  const responses = JSON.parse(localStorage.getItem("reportcheck:user-study") || "[]");
  responses.push(response);
  localStorage.setItem("reportcheck:user-study", JSON.stringify(responses));
  studyResult.textContent = `Saved locally. Responses collected: ${responses.length}`;
}

async function registerCustomTemplate() {
  const name = document.querySelector("#template-name").value.trim();
  const sections = document.querySelector("#template-sections").value
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);
  const minPages = Number(document.querySelector("#template-min-pages").value);
  const maxPages = Number(document.querySelector("#template-max-pages").value);
  try {
    const response = await fetch("/api/template/custom", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name,
        required_sections: sections,
        min_pages: minPages,
        max_pages: maxPages,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Template failed.");
    templateResult.textContent = `Registered: ${result.template_profile}`;
  } catch (error) {
    templateResult.textContent = error.message;
  }
}

async function generateSlideOutline() {
  if (!latestResult) return;
  const response = await fetch("/api/slides", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ report_text: latestResult.parsed.text }),
  });
  const result = await response.json();
  if (!response.ok) {
    slideResult.textContent = result.detail || "Slide generation failed.";
    return;
  }
  slideResult.innerHTML = result.slides
    .map((slide) => `${slide.slide}. ${slide.title}`)
    .join("<br>");
}

async function loadFacultyFeedback() {
  const response = await fetch("/api/feedback");
  const data = await response.json();
  if (!response.ok) {
    facultyFeedbackList.textContent = data.detail || "Feedback failed.";
    return;
  }
  facultyFeedbackList.innerHTML = data.items
    .map(
      (item) =>
        `<div><b>${escapeHtml(item.feedback)}</b> · ${escapeHtml(item.issue_id)} · ${escapeHtml(item.comment)}</div>`,
    )
    .join("");
}

async function saveAnnotation() {
  const historyId = document.querySelector("#annotation-history-id").value.trim();
  const issueId = Number(document.querySelector("#annotation-issue-id").value);
  const comment = document.querySelector("#annotation-comment").value.trim();
  if (!historyId || !comment) return;
  const response = await fetch("/api/annotations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ history_id: historyId, issue_id: issueId, comment }),
  });
  const result = await response.json();
  annotationResult.textContent =
    response.ok ? "Annotation saved." : result.detail || "Annotation failed.";
}

async function createShareLink() {
  const historyId = document.querySelector("#share-history-id").value.trim();
  if (!historyId) return;
  const response = await fetch("/api/share", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ history_id: historyId }),
  });
  const result = await response.json();
  shareResult.textContent = response.ok
    ? `${window.location.origin}${result.url}`
    : result.detail || "Share failed.";
}

fileInput.addEventListener("change", () => {
  setSelectedFile(fileInput.files[0]);
});

["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  });
});

dropZone.addEventListener("drop", (event) => {
  setSelectedFile(event.dataTransfer.files[0]);
});

reviewButton.addEventListener("click", reviewReport);
downloadButton.addEventListener("click", downloadPdf);
downloadJson.addEventListener("click", () => downloadStructured("json"));
downloadCsv.addEventListener("click", () => downloadStructured("csv"));
viewerButton.addEventListener("click", openViewer);
cancelReviewButton.addEventListener("click", cancelReview);
chatSend.addEventListener("click", chatWithReport);
chatQuestion.addEventListener("keydown", (event) => {
  if (event.key === "Enter") chatWithReport();
});
historyRefresh.addEventListener("click", loadHistory);
compareRevisions.addEventListener("click", compareRevisionFiles);
calculateMetrics.addEventListener("click", calculateEvaluationMetrics);
saveStudy.addEventListener("click", saveUserStudyResponse);
templateRegister.addEventListener("click", registerCustomTemplate);
generateSlides.addEventListener("click", generateSlideOutline);
facultyRefresh.addEventListener("click", loadFacultyFeedback);
annotationSave.addEventListener("click", saveAnnotation);
createShare.addEventListener("click", createShareLink);

function setSelectedFile(file) {
  if (!file) return;
  const extension = file.name.split(".").pop().toLowerCase();
  if (!["pdf", "docx"].includes(extension)) {
    uploadStatus.textContent = "Please choose a PDF or DOCX file.";
    selectedFile = null;
    reviewButton.disabled = true;
    return;
  }
  if (file.size > 20 * 1024 * 1024) {
    uploadStatus.textContent = "The file exceeds the 20 MB limit.";
    selectedFile = null;
    reviewButton.disabled = true;
    return;
  }

  selectedFile = file;
  uploadStatus.textContent = `${file.name} is ready to review.`;
  reviewButton.disabled = false;
}

async function reviewReport() {
  if (!selectedFile) return;
  reviewButton.disabled = true;
  uploadStatus.textContent = "Parsing and reviewing your report...";
  reviewResult.hidden = true;

  const form = new FormData();
  form.append("file", selectedFile);

  try {
    const mode = deepCheck.checked ? "deep" : "fast";
    const response = await fetch(
      `/api/review/async?mode=${mode}&template_profile=${templateProfile.value}&ai_declaration=${aiDeclaration.value}`,
      {
      method: "POST",
      body: form,
      },
    );
    const job = await response.json();
    if (!response.ok) {
      throw new Error(job.detail || "Review failed.");
    }
    activeReviewJobId = job.job_id;
    showProgress();
    await pollReviewJob();
  } catch (error) {
    uploadStatus.textContent = error.message;
  } finally {
    if (!activeReviewJobId) reviewButton.disabled = false;
  }
}

function showProgress() {
  reviewProgress.hidden = false;
  updateProgress("Queued", 0);
  uploadStatus.textContent = "Review started in the background.";
}

function updateProgress(stage, progress) {
  const safeProgress = Math.max(0, Math.min(100, Number(progress) || 0));
  progressStage.textContent = stage;
  progressPercent.textContent = `${safeProgress}%`;
  progressBar.style.width = `${safeProgress}%`;
  progressTrack.setAttribute("aria-valuenow", String(safeProgress));
}

async function pollReviewJob() {
  if (!activeReviewJobId) return;
  try {
    const response = await fetch(`/api/review/job/${activeReviewJobId}`);
    const job = await response.json();
    if (!response.ok) {
      throw new Error(job.detail || "Could not read review progress.");
    }

    updateProgress(job.stage, job.progress);
    if (job.status === "completed") {
      activeReviewJobId = null;
      reviewProgress.hidden = true;
      latestResult = job.result;
      renderResult(job.result);
      uploadStatus.textContent = "Review complete.";
      reviewButton.disabled = false;
      return;
    }
    if (job.status === "failed") {
      activeReviewJobId = null;
      reviewProgress.hidden = true;
      uploadStatus.textContent = job.error || "Review failed.";
      reviewButton.disabled = false;
      return;
    }
    if (job.status === "cancelled") {
      activeReviewJobId = null;
      reviewProgress.hidden = true;
      uploadStatus.textContent = "Review cancelled.";
      reviewButton.disabled = false;
      return;
    }

    reviewPollTimer = window.setTimeout(pollReviewJob, 500);
  } catch (error) {
    activeReviewJobId = null;
    reviewProgress.hidden = true;
    uploadStatus.textContent = error.message;
    reviewButton.disabled = false;
  }
}

async function cancelReview() {
  if (!activeReviewJobId) return;
  window.clearTimeout(reviewPollTimer);
  const jobId = activeReviewJobId;
  activeReviewJobId = null;
  try {
    const response = await fetch(`/api/review/job/${jobId}`, {
      method: "DELETE",
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Cancellation request failed.");
    }
  } catch (error) {
    uploadStatus.textContent =
      `Cancellation request failed: ${error.message}. The review may finish in the background.`;
    reviewProgress.hidden = true;
    reviewButton.disabled = false;
    return;
  }
  reviewProgress.hidden = true;
  uploadStatus.textContent = "Review cancelled.";
  reviewButton.disabled = false;
}

function renderResult(result) {
  document.querySelector("#quality-score").textContent = result.quality_score;
  document.querySelector("#score-ring").style.setProperty(
    "--score",
    `${result.quality_score}%`,
  );
  document.querySelector("#report-name").textContent = result.filename;
  document.querySelector("#report-details").textContent =
    `${result.parsed.page_count} page${result.parsed.page_count === 1 ? "" : "s"} · ` +
    `${result.parsed.text.split(/\s+/).filter(Boolean).length} words · ` +
    `${result.parsed.tables.length} table${result.parsed.tables.length === 1 ? "" : "s"}`;
  document.querySelector("#ai-score").textContent =
    result.ai_use_assessment.score;
  document.querySelector("#ai-assessment").textContent =
    result.ai_use_assessment.assessment;
  document.querySelector("#ai-confidence").textContent =
    `Confidence: ${result.ai_use_assessment.confidence}`;
  document.querySelector("#ai-method").textContent =
    `Method: ${result.ai_use_assessment.method}`;
  document.querySelector("#ai-disclaimer").textContent =
    result.ai_use_assessment.disclaimer;
  renderAiSectionScores(result.ai_use_assessment.section_scores || {});
  renderQualityBreakdown(result.quality_breakdown);
  renderFactVerification(result.fact_verification || []);

  renderSeveritySummary(result.issues);
  renderModuleTabs(result.issues);
  renderSeverityFilters();
  renderIssues();
  reviewResult.hidden = false;
  reviewResult.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderAiSectionScores(sectionScores) {
  const container = document.querySelector("#ai-section-scores");
  container.replaceChildren();
  Object.entries(sectionScores).forEach(([section, score]) => {
    const item = document.createElement("div");
    item.className = "ai-section-score";
    item.innerHTML =
      `<span>${section}</span>` +
      `<strong>${score}% AI-use likelihood</strong>` +
      `<div class="dimension-track"><i style="width:${score}%"></i></div>`;
    container.append(item);
  });
}

function renderQualityBreakdown(breakdown) {
  document.querySelector("#quality-grade").textContent =
    breakdown.grade || "-";
  const dimensions = document.querySelector("#quality-dimensions");
  dimensions.replaceChildren();
  Object.entries(breakdown.dimensions || {}).forEach(([name, points]) => {
    const weight = breakdown.weights[name];
    const item = document.createElement("div");
    item.className = "quality-dimension";
    const deductions = breakdown.deductions?.[name] || [];
    const details = deductions.length
      ? `<details><summary>Why marks were deducted</summary>${deductions.map(
          (deduction) =>
            `<p>${deduction.title} · ${severityLabel(deduction.severity)} · -${deduction.penalty}</p>`,
        ).join("")}</details>`
      : `<p class="no-deductions">No deductions</p>`;
    item.innerHTML =
      `<span>${name.replace("_", " ")}</span>` +
      `<strong>${points}/${weight}</strong>` +
      `<div class="dimension-track"><i style="width:${(points / weight) * 100}%"></i></div>` +
      details;
    dimensions.append(item);
  });
}

function renderFactVerification(verdicts) {
  const list = document.querySelector("#fact-verification-list");
  list.replaceChildren();
  if (!verdicts.length) {
    list.innerHTML = "<p>No factual claims were detected.</p>";
    return;
  }
  const header = document.createElement("div");
  header.className = "fact-header";
  header.innerHTML =
    "<span>Claim</span><span>Verdict</span><span>Evidence</span>" +
    "<span>Source</span><span>Page</span><span>Sources</span><span>Confidence</span>";
  list.append(header);
  verdicts.forEach((verdict) => {
    const card = document.createElement("article");
    card.className = "fact-verdict";
    const label = {
      supported: "Supported",
      contradicted: "Contradicted",
      unverifiable: "Not verified",
    }[verdict.label] || verdict.label;
    const source = verdict.evidence_url
      ? `<a href="${escapeHtml(verdict.evidence_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(verdict.source || "Open source")}</a>`
      : "<span>No source found</span>";
    card.innerHTML =
      `<div class="fact-cell fact-claim"><b>Claim</b><span>${escapeHtml(verdict.claim)}</span></div>` +
      `<div class="fact-cell fact-verdict-label ${verdict.label}"><b>Verdict</b><span>${label}</span></div>` +
      `<div class="fact-cell fact-evidence"><b>Evidence</b><span>${escapeHtml(verdict.evidence_excerpt || verdict.error || "No evidence excerpt.")}</span></div>` +
      `<div class="fact-cell fact-source"><b>Source</b>${source}</div>` +
      `<div class="fact-cell fact-page"><b>Page</b><span>${verdict.page_number || "Report-wide"}</span></div>` +
      `<div class="fact-cell fact-source-count"><b>Sources</b><span>${verdict.source_count || 0}</span></div>` +
      `<div class="fact-cell fact-confidence"><b>Confidence</b><span>${Math.round((verdict.confidence || 0) * 100)}%</span></div>`;
    list.append(card);
  });
}

function openViewer() {
  if (!latestResult || !selectedFile) {
    uploadStatus.textContent = "Review a report before opening the page viewer.";
    return;
  }

  window.openInlineViewer(latestResult, selectedFile);
}

function renderSeveritySummary(issues) {
  const summary = document.querySelector("#severity-summary");
  summary.replaceChildren();
  [
    ["critical", "Critical"],
    ["high", "Major"],
    ["medium", "Minor"],
    ["low", "Low"],
  ].forEach(([severity, label]) => {
    const count = issues.filter(
      (issue) =>
        issue.severity === severity ||
        false,
    ).length;
    const item = document.createElement("div");
    item.className = "severity-count";
    item.innerHTML = `<strong>${count}</strong><span>${label}</span>`;
    summary.append(item);
  });
}

function renderModuleTabs(issues) {
  const modules = [
    ["all", "All"],
    ["structure", "Structure"],
    ["language", "Language"],
    ["numeric", "Numbers"],
    ["citation", "Citations"],
    ["fact_verification", "Facts"],
  ];
  moduleTabs.replaceChildren();
  modules.forEach(([module, label]) => {
    const count =
      module === "all"
        ? issues.length
        : issues.filter((issue) => issue.module === module).length;
    const button = document.createElement("button");
    button.type = "button";
    button.className = `module-tab ${activeModule === module ? "active" : ""}`;
    button.innerHTML = `${label}<span>${count}</span>`;
    button.addEventListener("click", () => {
      activeModule = module;
      renderModuleTabs(issues);
      renderIssues();
    });
    moduleTabs.append(button);
  });
}

function renderSeverityFilters() {
  severityFilters.replaceChildren();
  [
    ["critical", "Critical"],
    ["high", "Major"],
    ["medium", "Minor"],
    ["low", "Low"],
  ].forEach(([severity, labelText]) => {
    const labelElement = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = activeSeverities.has(severity);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) activeSeverities.add(severity);
      else activeSeverities.delete(severity);
      renderIssues();
    });
    labelElement.append(checkbox, document.createTextNode(labelText));
    severityFilters.append(labelElement);
  });
}

function renderIssues() {
  const issues = latestResult.issues.filter(
    (issue) =>
      activeSeverities.has(issue.severity) &&
      (activeModule === "all" || issue.module === activeModule),
  );

  issueList.replaceChildren();
  if (!issues.length) {
    const empty = document.createElement("p");
    empty.textContent = "No issues match these filters.";
    issueList.append(empty);
  }

  issues.forEach((issue) => {
    const card = document.createElement("article");
    card.className = `issue ${issue.severity}`;
    const header = document.createElement("div");
    header.className = "issue-header";
    const badge = document.createElement("span");
    badge.className = "severity-badge";
    badge.textContent = severityLabel(issue.severity);
    const title = document.createElement("strong");
    title.textContent = issue.title;
    header.append(badge, title);

    const location = document.createElement("div");
    location.className = "issue-location";
    location.textContent = issue.page_number
      ? `Where: Page ${issue.page_number}`
      : "Where: Report-wide";

    const description = document.createElement("p");
    description.textContent = issue.description;

    const fix = document.createElement("p");
    fix.className = "issue-fix";
    fix.textContent = `Fix: ${issue.suggestion}`;

    card.append(header, location, description, fix);
    if (issue.source_url) {
      const source = document.createElement("p");
      source.className = "issue-source";
      source.innerHTML =
        `<b>${escapeHtml(issue.verdict_label || "Evidence")}:</b> ` +
        `<a href="${escapeHtml(issue.source_url)}" target="_blank" rel="noopener noreferrer">Open source</a>`;
      card.append(source);
    } else if (issue.evidence_status === "no_source_found") {
      const source = document.createElement("p");
      source.className = "issue-source";
      source.textContent = "No source found";
      card.append(source);
    }
    if (issue.evidence_excerpt) {
      const evidence = document.createElement("p");
      evidence.className = "issue-evidence";
      evidence.textContent = `Evidence: ${issue.evidence_excerpt}`;
      card.append(evidence);
    }
    if (issue.excerpt) {
      const excerpt = document.createElement("p");
      excerpt.className = "issue-excerpt";
      excerpt.textContent = `Text: ${issue.excerpt.trim()}`;
      card.append(excerpt);
    }
    issueList.append(card);
    card.addEventListener("click", () => {
      issue.id = issue.id ?? index;
      window.openInlineViewer(latestResult, selectedFile, issue.id);
    });
  });
}

function severityLabel(severity) {
  return {
    critical: "Critical",
    high: "Major",
    medium: "Minor",
    low: "Low",
  }[severity] || severity;
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = value;
  return element.innerHTML;
}

async function downloadPdf() {
  if (!latestResult) return;
  downloadButton.disabled = true;
  downloadButton.textContent = "Creating PDF...";
  try {
    const response = await fetch("/api/export/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(latestResult),
    });
    if (!response.ok) throw new Error("PDF export failed.");
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${latestResult.filename.replace(/\.[^.]+$/, "")}-review.pdf`;
    link.click();
    URL.revokeObjectURL(url);
  } catch (error) {
    uploadStatus.textContent = error.message;
  } finally {
    downloadButton.disabled = false;
    downloadButton.textContent = "Download review PDF";
  }

  async function downloadStructured(format) {
    if (!latestResult) return;
    const response = await fetch(`/api/export/${format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(latestResult),
    });
    if (!response.ok) return;
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `report-review.${format}`;
    link.click();
    URL.revokeObjectURL(url);
  }

  async function chatWithReport() {
    const question = chatQuestion.value.trim();
    if (!question || !latestResult) return;
    chatSend.disabled = true;
    chatHistory.innerHTML +=
      `<div class="chat-message user"><b>You:</b> ${escapeHtml(question)}</div>`;
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          report_text: latestResult.parsed.text,
          pages: latestResult.parsed.pages,
        }),
      });
      const answer = await response.json();
      if (!response.ok) throw new Error(answer.detail || "Chat failed.");
      chatHistory.innerHTML +=
        `<div class="chat-message assistant"><b>ReportCheck:</b> ${escapeHtml(answer.answer)} ` +
        `${answer.source_page ? `<span>Source: page ${answer.source_page}</span>` : ""}</div>`;
    } catch (error) {
      chatHistory.innerHTML +=
        `<div class="chat-message assistant"><b>Error:</b> ${escapeHtml(error.message)}</div>`;
    } finally {
      chatQuestion.value = "";
      chatSend.disabled = false;
      chatHistory.scrollTop = chatHistory.scrollHeight;
    }

    async function loadHistory() {
      try {
        const response = await fetch("/api/history");
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "History failed.");
        historyList.replaceChildren();
        data.items.forEach((item) => {
          const row = document.createElement("div");
          row.className = "history-row";
          row.innerHTML =
            `<strong>${escapeHtml(item.filename)}</strong>` +
            `<span>${escapeHtml(item.created_at)}</span>` +
            `<button type="button">Open review</button>`;
          row.querySelector("button").addEventListener("click", async () => {
            const detail = await fetch(`/api/history/${item.history_id}`);
            const result = await detail.json();
            if (!detail.ok) return;
            latestResult = result;
            renderResult(result);
          });
          historyList.append(row);
        });
      } catch (error) {
        historyList.textContent = error.message;
      }

      async function compareRevisionFiles() {
        if (!oldReviewFile.files[0] || !newReviewFile.files[0]) return;
        comparisonResult.textContent = "Reviewing both reports...";
        const reviewFile = async (file) => {
          const form = new FormData();
          form.append("file", file);
          const response = await fetch("/api/review?mode=fast", {
            method: "POST",
            body: form,
          });
          if (!response.ok) throw new Error("A report could not be reviewed.");
          return response.json();
        };
        try {
          const [oldResult, newResult] = await Promise.all([
            reviewFile(oldReviewFile.files[0]),
            reviewFile(newReviewFile.files[0]),
          ]);
          const response = await fetch("/api/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ old: oldResult, new: newResult }),
          });
          const result = await response.json();
          if (!response.ok) throw new Error(result.detail || "Comparison failed.");
          comparisonResult.innerHTML =
            `<b>Quality change:</b> ${result.quality_change}<br>` +
            `<b>Resolved:</b> ${result.resolved_count}<br>` +
            `<b>Introduced:</b> ${result.introduced_count}<br>` +
            `<b>Unchanged:</b> ${result.unchanged_count}`;
        } catch (error) {
          comparisonResult.textContent = error.message;
        }

        async function calculateEvaluationMetrics() {
          const predicted = predictedLabels.value.split(",").map((value) => value.trim()).filter(Boolean);
          const expected = expectedLabels.value.split(",").map((value) => value.trim()).filter(Boolean);
          try {
            const response = await fetch("/api/evaluation/metrics", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ predicted, expected }),
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Metrics failed.");
            evaluationResult.innerHTML =
              `<b>Macro-F1:</b> ${result.macro_f1.toFixed(3)}<br>` +
              Object.entries(result)
                .filter(([key]) => key !== "macro_f1")
                .map(([key, value]) => `${key}: ${value.toFixed(3)}`)
                .join("<br>");
          } catch (error) {
            evaluationResult.textContent = error.message;
          }
        }

        function saveUserStudyResponse() {
          const response = {
            usefulness: Number(document.querySelector("#study-usefulness").value),
            time_saved_minutes: Number(document.querySelector("#study-time").value),
            false_positive_count: Number(document.querySelector("#study-false-positive").value),
            saved_at: new Date().toISOString(),
          };
          const responses = JSON.parse(localStorage.getItem("reportcheck:user-study") || "[]");
          responses.push(response);
          localStorage.setItem("reportcheck:user-study", JSON.stringify(responses));
          studyResult.textContent =
            `Saved locally. Responses collected: ${responses.length}`;
        }

        async function registerCustomTemplate() {
          const name = document.querySelector("#template-name").value.trim();
          const sections = document.querySelector("#template-sections").value
            .split(",")
            .map((value) => value.trim())
            .filter(Boolean);
          const minPages = Number(document.querySelector("#template-min-pages").value);
          const maxPages = Number(document.querySelector("#template-max-pages").value);
          try {
            const response = await fetch("/api/template/custom", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                name,
                required_sections: sections,
                min_pages: minPages,
                max_pages: maxPages,
              }),
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Template failed.");
            templateResult.textContent =
              `Registered: ${result.template_profile}`;
          } catch (error) {
            templateResult.textContent = error.message;
          }

          async function generateSlideOutline() {
            if (!latestResult) return;
            const response = await fetch("/api/slides", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ report_text: latestResult.parsed.text }),
            });
            const result = await response.json();
            if (!response.ok) {
              slideResult.textContent = result.detail || "Slide generation failed.";
              return;
            }

            async function loadFacultyFeedback() {
              const response = await fetch("/api/feedback");
              const data = await response.json();
              if (!response.ok) {
                facultyFeedbackList.textContent = data.detail || "Feedback failed.";
                return;
              }

              async function saveAnnotation() {
                const historyId = document.querySelector("#annotation-history-id").value.trim();
                const issueId = Number(document.querySelector("#annotation-issue-id").value);
                const comment = document.querySelector("#annotation-comment").value.trim();
                if (!historyId || !comment) return;
                const response = await fetch("/api/annotations", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ history_id: historyId, issue_id: issueId, comment }),
                });
                const result = await response.json();
                annotationResult.textContent =
                  response.ok ? "Annotation saved." : result.detail || "Annotation failed.";
              }

              async function createShareLink() {
                const historyId = document.querySelector("#share-history-id").value.trim();
                if (!historyId) return;
                const response = await fetch("/api/share", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ history_id: historyId }),
                });
                const result = await response.json();
                shareResult.textContent = response.ok
                  ? `${window.location.origin}${result.url}`
                  : result.detail || "Share failed.";
              }
              facultyFeedbackList.innerHTML = data.items
                .map(
                  (item) =>
                    `<div><b>${escapeHtml(item.feedback)}</b> · ${escapeHtml(item.issue_id)} · ${escapeHtml(item.comment)}</div>`,
                )
                .join("");
            }
            slideResult.innerHTML = result.slides
              .map((slide) => `${slide.slide}. ${slide.title}`)
              .join("<br>");
          }
        }
      }
    }
  }
}
