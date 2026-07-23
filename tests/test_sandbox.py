import pytest

from discovery_agent.sandbox import LocalSandbox, SandboxViolation


def test_sandbox_lists_and_reads_only_inside_root(tmp_path):
    (tmp_path / "example.txt").write_text("safe", encoding="utf-8")
    sandbox = LocalSandbox(tmp_path)
    assert sandbox.list_files() == ["example.txt"]
    assert sandbox.read_text("example.txt") == "safe"
    with pytest.raises(SandboxViolation):
        sandbox.read_text("../outside.txt")


def test_sandbox_rejects_shell_and_unapproved_python(tmp_path):
    sandbox = LocalSandbox(tmp_path)
    with pytest.raises(SandboxViolation):
        sandbox.run(["bash", "-c", "echo unsafe"])
    with pytest.raises(SandboxViolation):
        sandbox.run(["python3", "-m", "http.server"])
    with pytest.raises(SandboxViolation):
        sandbox.run(["find", "/etc"])


def test_sandbox_runs_allowlisted_command(tmp_path):
    sandbox = LocalSandbox(tmp_path)
    result = sandbox.run(["pwd"])
    assert result.exit_code == 0
    assert str(tmp_path) in result.stdout
