from typing import Literal

from ..agents import SubagentPool
from ..models import AnalysisStatus, ValidationResult
from ..tools import CentralToolRegistry
from .base import WorkflowState, read_record, write_record


class ValidateNode:
    """Run deterministic checks, specialist review, and approval policy."""

    def __init__(self, subagents: SubagentPool, tools: CentralToolRegistry):
        self.subagents = subagents
        self.tools = tools

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        validator_task = next((task for task in record.plan if task.agent == "validator"), None)
        if validator_task:
            validator_task.status = "running"
            validator_task.attempts += 1

        checks = {
            "story_present": record.story is not None,
            "acceptance_criteria_testable": bool(
                record.story
                and len(record.story.acceptance_criteria) >= 2
                and all(len(item) >= 20 for item in record.story.acceptance_criteria)
            ),
            "tasks_terminal": all(
                task.status in {"completed", "blocked"}
                for task in record.plan
                if task.agent != "validator"
            ),
            "design_present": bool(record.findings.get("design")),
            "evidence_available": any(item.status != "unknown" for item in record.evidence),
        }
        issues = [name.replace("_", " ") for name, passed in checks.items() if not passed]
        self._run_sandbox_check(checks, issues)
        score = sum(checks.values()) / len(checks)

        if record.provider != "demo":
            validation_context = (
                f"Checks: {checks}\nIssues: {issues}\n"
                f"Design: {record.findings.get('design', {})}"
            )
            try:
                record.findings["validator_review"] = await self.subagents.run(
                    record.provider,
                    "validator",
                    "Review deterministic validation and identify unsupported claims or safety gaps.",
                    validation_context,
                )
            except Exception as exc:
                issues.append(f"Validator subagent failed: {exc}")
                checks["validator_subagent"] = False
                score = sum(checks.values()) / len(checks)

        record.validation = ValidationResult(
            passed=all(checks.values()),
            score=score,
            checks=checks,
            issues=issues,
            recommendations=["Resolve blocked tasks or explicitly accept their evidence gaps."]
            if issues
            else [],
        )
        if validator_task:
            validator_task.status = "completed" if record.validation.passed else "blocked"
            validator_task.result = (
                f"Validation score {record.validation.score:.0%}; "
                f"issues: {', '.join(record.validation.issues) or 'none'}"
            )
        record.sandbox_audit = list(self.tools.audit)
        self._apply_approval_policy(record)
        return write_record(record)

    def _run_sandbox_check(self, checks: dict[str, bool], issues: list[str]) -> None:
        try:
            command = self.tools.sandbox.run(["python3", "-m", "compileall", "-q", "src"])
            self.tools.audit.append(
                {
                    "tool": "validator_sandbox",
                    "command": command.command,
                    "exit_code": command.exit_code,
                    "truncated": command.truncated,
                }
            )
            checks["sandbox_compile"] = command.exit_code == 0
            if command.exit_code != 0:
                issues.append("sandbox compile check failed")
        except Exception as exc:
            checks["sandbox_compile"] = False
            issues.append(f"sandbox validation unavailable: {exc}")

    @staticmethod
    def _apply_approval_policy(record) -> None:
        if record.approval_response and record.approval_response.startswith("REJECTED:"):
            record.status = AnalysisStatus.NEEDS_CLARIFICATION
            record.pending_prompt = "The design was rejected. Supply revised direction for a new analysis."
        elif not record.auto_approve_design and record.approval_response is None:
            record.status = AnalysisStatus.NEEDS_APPROVAL
            gap = " Validation has unresolved gaps." if not record.validation.passed else ""
            record.pending_prompt = (
                "Review the plan, task evidence, validator result, and proposed design before "
                f"publication.{gap}"
            )
        else:
            record.status = AnalysisStatus.RUNNING
            record.pending_prompt = None


async def route_after_validation(
    state: WorkflowState,
) -> Literal["replan", "stop", "continue"]:
    record = read_record(state)
    if record.validation and not record.validation.passed and record.replan_count < 2:
        return "replan"
    return "continue" if record.status == AnalysisStatus.RUNNING else "stop"

