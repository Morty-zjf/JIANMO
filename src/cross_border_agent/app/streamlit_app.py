"""Local, demo-only Streamlit entry point for the approved D1 workflow."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from cross_border_agent.app.service import (
    ApplicationPaths,
    build_approval_command,
    build_d1_workflow,
    build_m04_workflow,
    build_r1_m04_workflow,
    csv_headers_from_content,
    export_current_report,
    read_current_report,
    save_m04_upload,
)
from cross_border_agent.observability import summarize_workflow_state
from cross_border_agent.schemas import ApprovalAction

PROJECT_ROOT = Path(__file__).parents[3]
PATHS = ApplicationPaths(PROJECT_ROOT, PROJECT_ROOT / "runtime")


def main() -> None:
    st.set_page_config(page_title="Cross-border Agent Demo", layout="wide")
    st.title("Cross-border Product Intelligence Agent")
    st.warning(
        "Controlled technical demo only. It is not a market, legal, logistics, "
        "or profit recommendation."
    )
    actor_id = st.text_input("Reviewer ID", value="local-reviewer")
    mode = st.radio("Run mode", ("Full decision: D1 demo", "Module analysis"))
    if mode == "Module analysis":
        _render_m04_start(actor_id)
        state = st.session_state.get("state")
        workflow = st.session_state.get("workflow")
        if isinstance(state, dict) and workflow is not None:
            _render_state(state)
            if isinstance(state.get("report_header"), dict):
                _render_review(workflow, str(st.session_state["workflow_key"]), state, actor_id)
        return
    st.caption("Data basis: standard_demo · real_time: false · technical_demo_sufficient: true")
    st.text_area(
        "Data description (for reviewer context only; not used as evidence)", disabled=False
    )
    if st.button("Start D1 demo", type="primary"):
        try:
            workflow = build_d1_workflow(PATHS, actor_id, datetime.now(timezone.utc))
            key = f"d1-{datetime.now(timezone.utc).timestamp():.6f}"
            result = workflow.run(key)
            st.session_state["workflow"] = workflow
            st.session_state["workflow_key"] = key
            st.session_state["state"] = result.state
            st.success("Workflow paused for explicit review.")
        except (ValueError, RuntimeError) as error:
            st.error(str(error))
    state = st.session_state.get("state")
    workflow = st.session_state.get("workflow")
    if not isinstance(state, dict) or workflow is None:
        return
    _render_state(state)
    if isinstance(state.get("report_header"), dict):
        _render_review(workflow, str(st.session_state["workflow_key"]), state, actor_id)


def _render_m04_start(actor_id: str) -> None:
    st.selectbox("Module", ("M04 review analysis",), disabled=True)
    dataset_kind = st.radio(
        "Dataset",
        ("Registered R1 local snapshot", "Temporary CSV upload"),
        help="The registered snapshot carries its approved local-POC source and permission record.",
    )
    if dataset_kind == "Registered R1 local snapshot":
        st.info(
            "R1 local POC snapshot: review-wide analysis only; "
            "product and market claims are disabled. Username and label are excluded."
        )
        if st.button("Start registered R1 analysis", type="primary"):
            try:
                now = datetime.now(timezone.utc)
                workflow = build_r1_m04_workflow(PATHS, actor_id, now)
                key = f"m04-r1-{now.timestamp():.6f}"
                result = workflow.run(key)
                st.session_state["workflow"] = workflow
                st.session_state["workflow_key"] = key
                st.session_state["state"] = result.state
                st.success("R1 analysis reached its current review or input-required state.")
            except (ValueError, RuntimeError) as error:
                st.error(str(error))
        return

    upload = st.file_uploader("Review CSV", type=["csv"])
    source_name = st.text_input("Source name")
    license_or_permission = st.text_input("License or permission declaration")
    st.info("This upload runs M04 only and never upgrades to a full decision.")
    field_mapping = _render_field_mapping(upload)
    if st.button("Start M04 analysis", type="primary"):
        if upload is None or field_mapping is None:
            st.error("A review CSV with rating and review text mappings is required.")
            return
        try:
            now = datetime.now(timezone.utc)
            asset_path = save_m04_upload(PATHS, upload.name, upload.getvalue())
            workflow = build_m04_workflow(
                PATHS,
                actor_id,
                asset_path,
                source_name,
                license_or_permission,
                now,
                field_mapping,
            )
            key = f"m04-{now.timestamp():.6f}"
            result = workflow.run(key)
            st.session_state["workflow"] = workflow
            st.session_state["workflow_key"] = key
            st.session_state["state"] = result.state
            st.success("M04 workflow reached its current review or input-required state.")
        except (ValueError, RuntimeError) as error:
            st.error(str(error))


def _render_field_mapping(upload: object | None) -> dict[str, str] | None:
    if upload is None:
        return None
    try:
        headers = csv_headers_from_content(upload.getvalue())
    except ValueError:
        st.error("The CSV must be UTF-8 with one non-empty header row.")
        return None
    st.caption(
        "Map the CSV columns to the fields used by M04. "
        "Mapping is explicit; no column meaning is guessed."
    )
    rating = st.selectbox(
        "Rating column",
        headers,
        index=headers.index("Rating") if "Rating" in headers else 0,
        key="m04_rating",
    )
    review_text = st.selectbox(
        "Review text column",
        headers,
        index=headers.index("Comment") if "Comment" in headers else min(1, len(headers) - 1),
        key="m04_review_text",
    )
    if rating == review_text:
        st.error("Rating and review text must use different CSV columns.")
        return None
    return {"rating": rating, "review_text": review_text}


def _render_state(state: dict[str, object]) -> None:
    st.subheader("Run evidence")
    st.json(summarize_workflow_state(state))
    header = state.get("report_header")
    if isinstance(header, dict):
        st.caption(f"Report: {header.get('report_id')} · status: {header.get('review_status')}")
        try:
            st.code(read_current_report(PATHS, state), language="markdown")
        except ValueError as error:
            st.error(str(error))


def _render_review(
    workflow: object, workflow_key: str, state: dict[str, object], actor_id: str
) -> None:
    st.subheader("Explicit report review")
    action = ApprovalAction(st.selectbox("Action", [item.value for item in ApprovalAction]))
    confirmed = st.checkbox("I explicitly confirm acceptance of this exact report version.")
    detail = st.text_area("Comment / requested change / requested data / rejection reason")
    if st.button("Submit review action"):
        try:
            command = build_approval_command(state, actor_id, action, confirmed, detail or None)
            result = workflow.resume(workflow_key, command)
            st.session_state["state"] = result.state
            st.success("Review action recorded.")
        except (KeyError, ValueError) as error:
            st.error(str(error))
    if st.button("Export accepted report"):
        try:
            receipt = export_current_report(PATHS, state)
            st.success(f"Exported: {receipt.path}")
        except ValueError as error:
            st.error(str(error))


if __name__ == "__main__":
    main()
