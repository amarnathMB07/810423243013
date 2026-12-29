const PDFJS_URL =
  "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.mjs";
const PDFJS_WORKER_URL =
  "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/pdf.worker.mjs";

const viewer = document.querySelector("#inline-viewer");
const pagesContainer = document.querySelector("#inline-document-pages");
const pageSelect = document.querySelector("#inline-page-select");
const issueList = document.querySelector("#inline-issue-list");
const issueCount = document.querySelector("#inline-issue-count");
const reportName = document.querySelector("#inline-report-name");
const closeButton = document.querySelector("#inline-viewer-close");
const clearButton = document.querySelector("#inline-panel-clear");

let result = null;
let selectedFile = null;
let activeIssueId = null;
let pageObservers = [];

closeButton.addEventListener("click", () => {
  viewer.hidden = true;
});

clearButton.addEventListener("click", clearHighlight);

window.openInlineViewer = async (reviewResult, file, issueId = null) => {
  result = reviewResult;
  selectedFile = file;
  activeIssueId = null;
  viewer.hidden = false;
  pagesContainer.replaceChildren();
  pageSelect.replaceChildren();
  reportName.textContent = result.filename;
  issueCount.textContent =
    `${result.issues.length} issue${result.issues.length === 1 ? "" : "s"}`;
  renderIssueList();
  viewer.scrollIntoView({ behavior: "smooth", block: "start" });

  if (result.file_type === "pdf" && selectedFile) {
    await renderPdf(selectedFile);
  } else if (result.file_type === "docx" && selectedFile) {
    const form = new FormData();
    form.append("file", selectedFile);
    try {
      const response = await fetch("/api/convert/docx", {
        method: "POST",
        body: form,
      });
      if (!response.ok) throw new Error("DOCX conversion failed.");
      await renderPdf(await response.blob());
    } catch {
      renderTextPages(result.parsed.pages || [result.parsed.text]);
    }
  } else {
    renderTextPages(result.parsed.pages || [result.parsed.text]);
  }
  if (issueId !== null) {
    selectIssue(result.issues[issueId]);
  }
};

async function renderPdf(file) {
  pagesContainer.innerHTML =
    '<div class="inline-viewer-loading">Loading PDF pages...</div>';
  try {
    const pdfjsLib = await import(PDFJS_URL);
    pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER_URL;
    const pdf = await pdfjsLib.getDocument({ data: await file.arrayBuffer() }).promise;
    pagesContainer.replaceChildren();
    buildPageSelect(pdf.numPages);

    for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber += 1) {
      createPageShell(pageNumber);
    }

    observePages(async (pageNumber, shell) => {
      const page = await pdf.getPage(pageNumber);
      await renderPdfPage(page, shell, pdfjsLib);
    });
  } catch {
    renderTextPages(result.parsed.pages || [result.parsed.text]);
  }
}

function createPageShell(pageNumber) {
  const shell = document.createElement("article");
  shell.className = "inline-page-shell";
  shell.dataset.page = pageNumber;
  shell.innerHTML = `
    <div class="inline-page-label">
      <span>Page ${pageNumber}</span>
      <span class="inline-page-marker"></span>
    </div>
    <div class="inline-page-content">
      <canvas class="inline-pdf-canvas"></canvas>
      <div class="inline-text-layer"></div>
    </div>
  `;
  pagesContainer.append(shell);
}

function buildPageSelect(pageCount) {
  pageSelect.replaceChildren();
  for (let pageNumber = 1; pageNumber <= pageCount; pageNumber += 1) {
    pageSelect.append(
      new Option(`Page ${pageNumber} of ${pageCount}`, pageNumber),
    );
  }
  pageSelect.onchange = () => {
    document
      .querySelector(`.inline-page-shell[data-page="${pageSelect.value}"]`)
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
}

function observePages(renderCallback) {
  pageObservers.forEach((observer) => observer.disconnect());
  pageObservers = [];

  const renderObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting || entry.target.dataset.rendered === "true") {
          return;
        }
        entry.target.dataset.rendered = "true";
        renderCallback(Number(entry.target.dataset.page), entry.target).catch(() => {
          entry.target.dataset.rendered = "false";
        });
      });
    },
    { rootMargin: "700px 0px" },
  );

  const pageObserver = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (visible) pageSelect.value = visible.target.dataset.page;
    },
    { threshold: [0.25, 0.55] },
  );

  document.querySelectorAll(".inline-page-shell").forEach((shell) => {
    renderObserver.observe(shell);
    pageObserver.observe(shell);
  });
  pageObservers.push(renderObserver, pageObserver);
}

async function renderPdfPage(page, shell, pdfjsLib) {
  const viewport = page.getViewport({ scale: 1.35 });
  const canvas = shell.querySelector("canvas");
  const context = canvas.getContext("2d");
  canvas.width = viewport.width;
  canvas.height = viewport.height;
  canvas.style.width = `${viewport.width}px`;
  canvas.style.height = `${viewport.height}px`;
  await page.render({ canvasContext: context, viewport }).promise;

  const textLayer = shell.querySelector(".inline-text-layer");
  textLayer.style.width = `${viewport.width}px`;
  textLayer.style.height = `${viewport.height}px`;
  const textContent = await page.getTextContent();
  shell.__pdfTextItems = textContent.items;
  shell.__pdfViewport = viewport;
  const layer = new pdfjsLib.TextLayer({
    textContentSource: textContent,
    container: textLayer,
    viewport,
  });
  await layer.render();
  markPdfPage(shell, Number(shell.dataset.page));
}

function renderTextPages(pages) {
  pagesContainer.replaceChildren();
  buildPageSelect(pages.length || 1);
  (pages.length ? pages : ["No text extracted"]).forEach((text, index) => {
    const pageNumber = index + 1;
    const shell = document.createElement("article");
    shell.className = "inline-page-shell";
    shell.dataset.page = pageNumber;
    shell.innerHTML = `
      <div class="inline-page-label">
        <span>Page ${pageNumber}</span>
        <span class="inline-page-marker"></span>
      </div>
      <div class="inline-page-content">
        <div class="inline-text-page"></div>
      </div>
    `;
    shell.querySelector(".inline-text-page").textContent = text;
    pagesContainer.append(shell);
    markTextPage(shell, pageNumber);
  });
  observeTextPages();
}

function observeTextPages() {
  const observer = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (visible) pageSelect.value = visible.target.dataset.page;
    },
    { threshold: [0.25, 0.55] },
  );
  document.querySelectorAll(".inline-page-shell").forEach((shell) =>
    observer.observe(shell),
  );
  pageObservers.push(observer);
}

function renderIssueList() {
  issueList.replaceChildren();
  result.issues.forEach((issue, index) => {
    issue.id = index;
    const card = document.createElement("article");
    card.className = `inline-issue ${issue.severity}`;
    card.dataset.issueId = index;
    const savedStatus = localStorage.getItem(
      `reportcheck:issue-status:${result.filename}:${index}`,
    );
    issue.status = savedStatus || issue.status || "open";
    card.innerHTML = `
      <div class="inline-issue-top">
        <strong>${escapeHtml(issue.title)}</strong>
        <span class="inline-severity">${severityLabel(issue.severity)}</span>
      </div>
      <p>${issue.page_number ? `Page ${issue.page_number}` : "Report-wide"}</p>
      <p class="inline-reason"><b>Reason:</b> ${escapeHtml(issue.description)}</p>
      <p class="inline-fix"><b>Improved area:</b> ${escapeHtml(issue.suggestion)}</p>
      ${issue.source_url ? `<p class="inline-evidence"><b>${escapeHtml(issue.verdict_label || "Evidence")}:</b> <a href="${escapeHtml(issue.source_url)}" target="_blank" rel="noopener noreferrer">Open source</a></p>` : ""}
      ${issue.evidence_excerpt ? `<p class="inline-evidence"><b>Evidence:</b> ${escapeHtml(issue.evidence_excerpt)}</p>` : ""}
      ${issue.evidence_status === "no_source_found" ? `<p class="inline-evidence"><b>Evidence:</b> No source found</p>` : ""}
      ${issue.excerpt ? `<p class="inline-evidence"><b>Report text:</b> ${escapeHtml(issue.excerpt.trim())}</p>` : ""}
      <div class="inline-status-controls">
        <span class="inline-status">Status: ${escapeHtml(issue.status || "open")}</span>
        <button type="button" data-status="fixed">Mark fixed</button>
        <button type="button" data-status="dismissed">Dismiss</button>
      </div>
    `;
    card.querySelectorAll("[data-status]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        setIssueStatus(issue, button.dataset.status);
      });
    });
    card.addEventListener("click", () => selectIssue(issue));
    issueList.append(card);
  });
}

function setIssueStatus(issue, status) {
  issue.status = status;
  const card = document.querySelector(
    `.inline-issue[data-issue-id="${issue.id}"]`,
  );
  if (card) {
    card.dataset.status = status;
    card.querySelector(".inline-status").textContent =
      `Status: ${status}`;
  }
  window.dispatchEvent(
    new CustomEvent("reportcheck:issue-status", {
      detail: { issueId: issue.id, status },
    }),
  );
  localStorage.setItem(
    `reportcheck:issue-status:${result.filename}:${issue.id}`,
    status,
  );
}

function selectIssue(issue) {
  activeIssueId = issue.id;
  document.querySelectorAll(".inline-issue").forEach((card) => {
    card.classList.toggle("active", Number(card.dataset.issueId) === issue.id);
  });
  document
    .querySelectorAll(".inline-text-layer span, .inline-text-page mark")
    .forEach((element) => element.classList.remove("active-highlight"));
  document
    .querySelectorAll(
      `[data-issue-id="${issue.id}"], [data-issue-ids~="${issue.id}"]`,
    )
    .forEach((element) => element.classList.add("active-highlight"));

  if (issue.page_number) {
    document
      .querySelector(`.inline-page-shell[data-page="${issue.page_number}"]`)
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function clearHighlight() {
  activeIssueId = null;
  document.querySelectorAll(".inline-issue").forEach((card) =>
    card.classList.remove("active"),
  );
  document
    .querySelectorAll(".active-highlight")
    .forEach((element) => element.classList.remove("active-highlight"));
}

function markPdfPage(shell, pageNumber) {
  const issues = result.issues.filter((issue) => issue.page_number === pageNumber);
  shell.querySelector(".inline-page-marker").textContent =
    issues.length ? `${issues.length} issue${issues.length === 1 ? "" : "s"}` : "";
  const spans = Array.from(shell.querySelectorAll(".inline-text-layer span"));
  const pageText = result.parsed.pages[pageNumber - 1] || "";
  const spanRanges = buildSpanRanges(spans);

  issues.forEach((issue) => {
    const query = normalize(issue.evidence || issue.excerpt);
    if (!query) return;
    const issueOffset =
      issue.start_offset === null || issue.start_offset === undefined
        ? 0
        : normalize(pageText.slice(0, issue.start_offset)).length;
    const match = findClosestWordMatch(
      spanRanges.text,
      query,
      issueOffset,
    );
    if (!match) return;

    spanRanges.spans.forEach((spanRange, itemIndex) => {
      if (
        spanRange.end > match.start &&
        spanRange.start < match.end
      ) {
        spanRange.span.classList.add("issue-highlight");
        const currentIds = (spanRange.span.dataset.issueIds || "").split(" ");
        if (!currentIds.includes(String(issue.id))) {
          currentIds.push(String(issue.id));
          spanRange.span.dataset.issueIds = currentIds.filter(Boolean).join(" ");
        }
        createHighlightBox(
          shell,
          spanRange.span,
          issue.id,
          itemIndex,
        );
      }

      function createHighlightBox(shell, span, issueId, itemIndex) {
        const content = shell.querySelector(".inline-page-content");
        const contentRect = content.getBoundingClientRect();
        const rect = span.getBoundingClientRect();
        const item = shell.__pdfTextItems?.[itemIndex];
        const viewport = shell.__pdfViewport;
        let left = rect.left - contentRect.left;
        let top = rect.top - contentRect.top;
        let width = rect.width;
        let height = rect.height;
        if (item && viewport) {
          const transform = item.transform;
          const point1 = viewport.convertToViewportPoint(
            transform[4],
            transform[5],
          );
          const point2 = viewport.convertToViewportPoint(
            transform[4] + item.width,
            transform[5] + (item.height || 10),
          );
          left = Math.min(point1[0], point2[0]);
          top = Math.min(point1[1], point2[1]);
          width = Math.abs(point2[0] - point1[0]);
          height = Math.abs(point2[1] - point1[1]);
        }
        if (!width || !height) return;
        const box = document.createElement("div");
        box.className = "issue-highlight-box";
        box.dataset.issueId = issueId;
        box.style.left = `${left}px`;
        box.style.top = `${top}px`;
        box.style.width = `${width}px`;
        box.style.height = `${height}px`;
        if (activeIssueId === issueId) {
          box.classList.add("active-highlight");
        }
        content.append(box);
      }
    });
  });
}

function buildSpanRanges(spans) {
  let text = "";
  const ranges = spans.map((span) => {
    const normalized = normalize(span.textContent);
    if (!normalized) {
      return { span, start: text.length, end: text.length };
    }
    const start = text.length ? text.length + 1 : 0;
    text += `${text ? " " : ""}${normalized}`;
    return { span, start, end: text.length };
  });
  return { text, spans: ranges };
}

function findClosestWordMatch(text, query, targetOffset) {
  const regex = new RegExp(
    `(^|\\s)${escapeRegex(query)}(?=\\s|$)`,
    "g",
  );
  let match;
  let closest = null;
  while ((match = regex.exec(text)) !== null) {
    const start = match.index + match[1].length;
    const candidate = { start, end: start + query.length };
    if (
      !closest ||
      Math.abs(candidate.start - targetOffset) <
        Math.abs(closest.start - targetOffset)
    ) {
      closest = candidate;
    }
  }
  return closest;
}

function markTextPage(shell, pageNumber) {
  const issues = result.issues.filter((issue) => issue.page_number === pageNumber);
  shell.querySelector(".inline-page-marker").textContent =
    issues.length ? `${issues.length} issue${issues.length === 1 ? "" : "s"}` : "";
  const pageElement = shell.querySelector(".inline-text-page");
  issues.forEach((issue) => {
    const query = issue.evidence || issue.excerpt;
    if (query) markTextNode(pageElement, query, issue.id);
  });
}

function markTextNode(element, query, issueId) {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((node) => {
    const index = node.textContent.toLowerCase().indexOf(query.toLowerCase());
    if (index < 0) return;
    const mark = document.createElement("mark");
    mark.dataset.issueId = issueId;
    mark.textContent = node.textContent.slice(index, index + query.length);
    const fragment = document.createDocumentFragment();
    fragment.append(
      document.createTextNode(node.textContent.slice(0, index)),
      mark,
      document.createTextNode(node.textContent.slice(index + query.length)),
    );
    node.parentNode.replaceChild(fragment, node);
  });
}

function normalize(text) {
  return (text || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function escapeRegex(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = value;
  return element.innerHTML;
}

function severityLabel(severity) {
  return {
    critical: "Critical",
    high: "Major",
    medium: "Minor",
    low: "Low",
  }[severity] || severity;
}
