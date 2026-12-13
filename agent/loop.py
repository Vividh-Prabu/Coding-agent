import json
import sys
from agent.providers import chat_with_fallback
from agent.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS, init_sandbox_git, run_tests

SYSTEM_PROMPT = (
    "You are an autonomous AI coding agent. Your goal is to inspect the workspace, "
    "run pytest to diagnose failures, save a git_checkpoint before editing, fix bugs in "
    "the source files (NEVER weaken or delete test assertions), and re-run run_tests "
    "until EXIT_CODE is 0. If an edit makes things worse, call revert_last_edit."
)


def solve_bug(goal: str, preferred_provider: str | None = None, max_steps: int = 8):
    init_sandbox_git()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": goal},
    ]

    for step in range(1, max_steps + 1):
        print(f"\n=== Step {step}/{max_steps} ===")
        response, provider_name, model_name = chat_with_fallback(
            messages=messages, tools=TOOL_SCHEMAS, preferred=preferred_provider
        )
        msg = response.choices[0].message
        print(f"[{provider_name} | {model_name}]")

        # Convert assistant message to dict for clean history tracking
        assistant_entry = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            assistant_entry["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        messages.append(assistant_entry)

        # Completion Gate: verify tests actually pass before allowing the agent to stop
        if not msg.tool_calls:
            gate_result = run_tests()
            if "EXIT_CODE: 0" in gate_result:
                print("\n[Completion Gate PASSED] All tests pass!")
                print("Agent Summary:\n", msg.content)
                return True
            else:
                print("[Completion Gate BLOCKED] Tests are still failing. Forcing retry...")
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Completion Gate blocked your finish because pytest is still failing:\n"
                            f"{gate_result}\nFix the bug and verify EXIT_CODE: 0 before stopping."
                        ),
                    }
                )
                continue

        # Execute requested tool calls
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
                print(f"Tool: {fn_name}({args})")
                output = TOOL_FUNCTIONS[fn_name](**args)
            except Exception as e:
                output = f"Tool Error: {e}"

            preview = output[:220].replace("\n", " ")
            print(f"Observation: {preview}{'...' if len(output) > 220 else ''}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": output,
                }
            )

    print(f"\n[Stopped] Reached max_steps={max_steps} without passing all tests.")
    return False


if __name__ == "__main__":
    preferred = sys.argv[1] if len(sys.argv) > 1 else None
    solve_bug(
        "Find and fix the bug in the workspace so all pytest tests pass.",
        preferred_provider=preferred,
    )
