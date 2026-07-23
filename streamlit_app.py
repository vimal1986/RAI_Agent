import time

import httpx
import streamlit as st

from discovery_agent.config import get_settings

settings = get_settings()
st.set_page_config(page_title="Engineering Discovery Agent", page_icon="🔎", layout="wide")
st.title("Engineering Discovery Agent")
st.caption("Refine a request, investigate engineering evidence, and produce an approvable design.")


def api(method: str, path: str, **kwargs):
    try:
        response = httpx.request(method, f"{settings.api_base_url}{path}", timeout=60, **kwargs)
        response.raise_for_status()
        return response.json() if response.content else None
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail", exc.response.text)
        except ValueError:
            detail = exc.response.text
        st.error(detail)
    except httpx.HTTPError as exc:
        st.error(f"Cannot reach the API at {settings.api_base_url}: {exc}")
    return None


with st.sidebar:
    st.header("Run configuration")
    provider = st.selectbox("LLM provider", ["groq", "openai", "gemini", "demo"])
    st.caption("Groq is the default. API keys are configured on the server, never in this UI.")
    jira = st.text_input("Jira keys", placeholder="PAY-1842, PAY-1790")
    repositories = st.text_input("Repositories", placeholder="org/payments-service")
    confluence = st.text_input("Confluence pages", placeholder="123456, ADR-42")
    databases = st.text_input("Database connections", placeholder="payments-readonly")
    auto_approve = st.checkbox("Auto-approve design (development only)", value=False)

request_text = st.text_area(
    "Describe the requested change",
    height=160,
    placeholder="Add account-level webhook retry policies...",
)

if st.button("Start analysis", type="primary", disabled=len(request_text.strip()) < 10):
    payload = {
        "request": request_text,
        "provider": provider,
        "auto_approve_design": auto_approve,
        "sources": {
            "jira_keys": [x.strip() for x in jira.split(",") if x.strip()],
            "repositories": [x.strip() for x in repositories.split(",") if x.strip()],
            "confluence_pages": [x.strip() for x in confluence.split(",") if x.strip()],
            "database_connections": [x.strip() for x in databases.split(",") if x.strip()],
        },
    }
    created = api("POST", "/api/v1/analysis", json=payload)
    if created:
        st.session_state.thread_id = created["thread_id"]
        st.rerun()

thread_id = st.session_state.get("thread_id")
if thread_id:
    st.divider()
    col1, col2 = st.columns([3, 1])
    col1.subheader(f"Analysis `{thread_id[:12]}`")
    if col2.button("Refresh"):
        st.rerun()
    record = api("GET", f"/api/v1/analysis/{thread_id}")
    if record:
        st.status(f"Status: {record['status'].replace('_', ' ').title()}", expanded=False)
        if record.get("error"):
            st.error(record["error"])

        if record.get("story"):
            with st.expander("Refined user story", expanded=True):
                st.subheader(record["story"]["title"])
                st.write(record["story"]["story"])
                st.markdown("**Acceptance criteria**")
                for criterion in record["story"]["acceptance_criteria"]:
                    st.markdown(f"- {criterion}")

        if record.get("plan"):
            with st.expander("Planner and task agents", expanded=True):
                st.caption(f"Replans performed: {record.get('replan_count', 0)}")
                for task in record["plan"]:
                    st.markdown(
                        f"**{task['status'].upper()} · {task['title']}**  \n"
                        f"Agent: `{task['agent']}` · attempts: {task['attempts']}  \n"
                        f"{task.get('result') or 'Pending'}"
                    )

        if record.get("validation"):
            validation = record["validation"]
            with st.expander("Validator", expanded=not validation["passed"]):
                st.metric("Quality score", f"{validation['score']:.0%}")
                for name, passed in validation["checks"].items():
                    st.write(f"{'✅' if passed else '❌'} {name.replace('_', ' ').title()}")
                for issue in validation.get("issues", []):
                    st.warning(issue)

        if record.get("sandbox_audit"):
            with st.expander("Sandbox audit"):
                st.json(record["sandbox_audit"])

        if record["status"] in ("needs_clarification", "needs_approval"):
            st.warning(record.get("pending_prompt"))
            response = st.text_area("Human response", key=f"response-{record['status']}")
            if record["status"] == "needs_clarification":
                if st.button("Submit clarification", disabled=not response.strip()):
                    if api(
                        "POST",
                        f"/api/v1/analysis/{thread_id}/resume",
                        json={"action": "clarify", "response": response},
                    ):
                        st.rerun()
            else:
                if record.get("findings", {}).get("design"):
                    with st.expander("Proposed design", expanded=True):
                        st.json(record["findings"]["design"])
                approve, reject = st.columns(2)
                if approve.button("Approve design", type="primary", disabled=not response.strip()):
                    if api(
                        "POST",
                        f"/api/v1/analysis/{thread_id}/resume",
                        json={"action": "approve", "response": response},
                    ):
                        st.rerun()
                if reject.button("Reject design", disabled=not response.strip()):
                    if api(
                        "POST",
                        f"/api/v1/analysis/{thread_id}/resume",
                        json={"action": "reject", "response": response},
                    ):
                        st.rerun()

        if record.get("evidence"):
            with st.expander(f"Evidence ({len(record['evidence'])})"):
                for item in record["evidence"]:
                    st.markdown(
                        f"**{item['status'].upper()} · {item['title']}**  \n"
                        f"`{item['evidence_id']}` · confidence {item['confidence']:.0%}  \n"
                        f"{item['excerpt']}"
                    )

        if record.get("report"):
            st.subheader("Final technical design")
            st.markdown(record["report"])
            st.download_button(
                "Download Markdown",
                record["report"],
                file_name=f"technical-design-{thread_id[:12]}.md",
                mime="text/markdown",
            )
        elif record["status"] in ("queued", "running"):
            st.info("The analysis is running. Refresh shortly to see progress.")
            time.sleep(1)
            st.rerun()
