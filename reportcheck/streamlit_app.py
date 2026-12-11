import os

import requests
import streamlit as st


API_BASE_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
REVIEW_URL = f"{API_BASE_URL}/api/review"
EXPORT_URL = f"{API_BASE_URL}/api/export/pdf"

st.set_page_config(page_title="Project Report Reviewer", layout="wide")
st.title("AI-Based Project Report Reviewer")
st.caption("Upload a PDF or DOCX report for an in-memory review.")

uploaded = st.file_uploader("Project report", type=["pdf", "docx"])

if uploaded and st.button("Review report", type="primary"):
    try:
        with st.spinner("Parsing and reviewing the report..."):
            response = requests.post(
                REVIEW_URL,
                files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type)},
                timeout=120,
            )
    except requests.RequestException as error:
        st.error(f"Could not contact the API: {error}")
        st.stop()

    if response.status_code != 200:
        try:
            detail = response.json().get("detail", "Review failed.")
        except ValueError:
            detail = "Review failed."
        st.error(detail)
    else:
        result = response.json()
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Quality score", result["quality_score"])
        col2.metric("Issues", result["issue_count"])
        col3.metric("Pages", result["parsed"]["page_count"])
        col4.metric(
            "AI-use score",
            result["ai_use_assessment"]["score"],
            result["ai_use_assessment"]["assessment"],
        )

        st.subheader("Issues")
        if not result["issues"]:
            st.success("No issues found.")
        severity_filter = st.multiselect(
            "Filter by severity",
            ["critical", "high", "medium", "low"],
            default=["critical", "high", "medium", "low"],
        )
        for issue in result["issues"]:
            if issue["severity"] in severity_filter:
                with st.expander(f"{issue['severity'].upper()} - {issue['title']}"):
                    st.write(issue["description"])
                    st.write(f"Suggestion: {issue['suggestion']}")
                    if issue["evidence"]:
                        st.write(f"Evidence: {issue['evidence']}")

        st.subheader("Fact verification")
        if result["fact_verification"]:
            st.dataframe(
                [
                    {
                        "Claim": verdict["claim"],
                        "Label": verdict["label"],
                        "Confidence": f"{verdict['confidence']:.0%}",
                        "Evidence": verdict["evidence_url"] or verdict["error"],
                    }
                    for verdict in result["fact_verification"]
                ],
                use_container_width=True,
            )
        else:
            st.info("No factual claims were detected.")

        st.subheader("AI-use assessment")
        assessment = result["ai_use_assessment"]
        st.warning(assessment["disclaimer"])
        st.write(assessment["assessment"])
        st.write("Indicators:")
        for indicator in assessment["indicators"]:
            st.write(f"- {indicator}")

        st.subheader("Abstract vs results")
        comparison = result["abstract_vs_results"]
        st.write(f"Status: {comparison['status']}")
        if comparison["missing_from_results"]:
            st.write(
                "Abstract numbers missing from results: "
                + ", ".join(comparison["missing_from_results"])
            )

        st.subheader("Viva questions")
        for question in result["viva_questions"]:
            st.write(f"- {question}")

        try:
            pdf_response = requests.post(EXPORT_URL, json=result, timeout=120)
            if pdf_response.status_code == 200:
                st.download_button(
                    "Download review PDF",
                    data=pdf_response.content,
                    file_name=f"{uploaded.name.rsplit('.', 1)[0]}-review.pdf",
                    mime="application/pdf",
                )
            else:
                st.warning("PDF export is temporarily unavailable.")
        except requests.RequestException:
            st.warning("PDF export is temporarily unavailable.")

        st.subheader("Parsed report")
        st.text_area("Extracted text", result["parsed"]["text"], height=300)
