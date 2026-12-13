import subprocess
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent.parent / "sandbox_workspace"
IGNORED_DIRS = {".git", ".pytest_cache", "__pycache__"}


def safe_path(filename: str) -> Path:
    target = (WORKSPACE / filename).resolve()
    if not str(target).startswith(str(WORKSPACE)):
        raise ValueError("Access denied: path outside sandbox_workspace.")
    return target


def init_sandbox_git():
    """Initializes a local git repo inside sandbox_workspace for state backtracking."""
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    if not (WORKSPACE / ".git").exists():
        subprocess.run(["git", "init"], cwd=WORKSPACE, capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "agent@local"], cwd=WORKSPACE, check=True)
        subprocess.run(["git", "config", "user.name", "CodingAgent"], cwd=WORKSPACE, check=True)
    subprocess.run(["git", "add", "."], cwd=WORKSPACE, capture_output=True, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "initial state"],
        cwd=WORKSPACE,
        capture_output=True,
    )


def list_files() -> str:
    """Lists source and test files in the sandbox workspace."""
    files = [
        str(p.relative_to(WORKSPACE))
        for p in WORKSPACE.rglob("*")
        if p.is_file()
        and not any(part in IGNORED_DIRS for part in p.parts)
        and p.name != ".gitkeep"
    ]
    return "\n".join(sorted(files)) if files else "(empty workspace)"


def read_file(filename: str) -> str:
    """Reads a file from the sandbox workspace."""
    return safe_path(filename).read_text(encoding="utf-8")


def write_file(filename: str, content: str) -> str:
    """Writes or overwrites a file in the sandbox workspace."""
    path = safe_path(filename)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"Successfully updated {filename}"


def run_tests() -> str:
    """Runs pytest inside the sandbox workspace and returns exit code and output."""
    res = subprocess.run(
        ["pytest", "-v"],
        cwd=WORKSPACE,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return f"EXIT_CODE: {res.returncode}\n{res.stdout}\n{res.stderr}".strip()


def git_checkpoint(label: str) -> str:
    """Saves a git snapshot (State S_t) before making risky edits."""
    subprocess.run(["git", "add", "."], cwd=WORKSPACE, capture_output=True, check=True)
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", label],
        cwd=WORKSPACE,
        capture_output=True,
        text=True,
    )
    return f"Saved checkpoint: {label}"


def revert_last_edit() -> str:
    """Backtracks to the previous git checkpoint if a patch made tests worse."""
    res = subprocess.run(
        ["git", "reset", "--hard", "HEAD~1"],
        cwd=WORKSPACE,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        return f"Revert failed: {res.stderr}"
    return "Reverted workspace to previous checkpoint."


TOOL_FUNCTIONS = {
    "list_files": list_files,
    "read_file": read_file,
    "write_file": write_file,
    "run_tests": run_tests,
    "git_checkpoint": git_checkpoint,
    "revert_last_edit": revert_last_edit,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List all source and test files in the sandbox workspace.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the raw contents of a file from the sandbox workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Relative path to the file."}
                },
                "required": ["filename"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write or overwrite a file in the sandbox workspace with valid Python code (no line numbers).",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Relative path to the file."},
                    "content": {"type": "string", "description": "Complete updated file content."},
                },
                "required": ["filename", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run pytest in the sandbox workspace and return EXIT_CODE and output.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_checkpoint",
            "description": "Save a git state checkpoint before editing code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Short label for the checkpoint."}
                },
                "required": ["label"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "revert_last_edit",
            "description": "Backtrack to the previous git checkpoint if an edit made tests worse.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]
