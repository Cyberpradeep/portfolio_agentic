"""
Text AI Agent Service for Groq Qwen.
Executes typed queries with sub-300ms turnaround, resolving function calls,
synchronizing with the canonical session memory, and dispatching GenUI updates.
"""

import json
import re
import time
from typing import Any, Dict, List, Optional
from openai import AsyncOpenAI

from core.connection_registry import connection_registry
from core.services import data_service
from core.session_manager import session_manager
from text.config import (
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_BASE_URL,
    TEMPERATURE,
    MAX_TOKENS_TOOL,
    MAX_TOKENS_RESPONSE,
    MAX_SESSION_TURNS,
)
from text.prompts import TEXT_SYSTEM_PROMPT
from text.tools import TEXT_TOOLS, execute_text_tool

# Initialize AsyncOpenAI client targeting Groq
client = AsyncOpenAI(
    base_url=GROQ_BASE_URL,
    api_key=GROQ_API_KEY or "dummy_key_for_init",
)

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _clean_model_text(raw: Optional[str]) -> str:
    """Strip any stray <think>...</think> reasoning blocks emitted by Qwen3 models."""
    if not raw:
        return ""
    cleaned = _THINK_BLOCK_RE.sub("", raw)
    # Handle unclosed <think> prefix if truncated before </think>
    if "<think>" in cleaned.lower():
        cleaned = re.split(r"<think>", cleaned, maxsplit=1, flags=re.IGNORECASE)[0]
    return cleaned.strip()


def _infer_deterministic_tool(clean_text: str) -> Optional[Dict[str, Any]]:
    """
    Deterministic FSM fallback: if the LLM skips tool calling on an explicit GenUI
    intent (a common multi-turn imitation quirk), resolve the exact tool safely.
    """
    q = clean_text.lower()

    if any(k in q for k in ("github", "commit", "commits", "recent push", "open source", "open-source", "repo")):
        if "project" not in q and "detail" not in q:
            return {"name": "get_github_activity", "args": {}}

    if any(k in q for k in ("skill", "tech stack", "technologies", "frameworks", "proficienc")):
        return {"name": "show_skills", "args": {}}

    if any(k in q for k in ("certif", "credential", "ai-103", "ai-102", "ai-900", "gh-900", "azure ai")):
        return {"name": "show_certifications", "args": {}}

    if any(k in q for k in ("experience", "internship", "career", "work history", "elverve", "edunet")):
        return {"name": "show_experience", "args": {}}

    if any(k in q for k in ("cgpa", "gpa", "hsc", "college", "degree", "graduation", "education", "who is pradeep", "about pradeep", "tell me about yourself")):
        return {"name": "get_about", "args": {}}

    if any(k in q for k in ("featured project", "your project", "all project", "show project", "list project", "see project")):
        return {"name": "show_projects", "args": {}}

    matched_proj = data_service.find_project(clean_text)
    if matched_proj and any(k in q for k in ("tell me about", "detail", "explain", "architecture", "project")):
        return {"name": "get_project_details", "args": {"project_name": matched_proj["name"]}}

    if any(k in q for k in ("philosophy", "okf", "knowledge graph", "pr ", "pull request", "harness2", "openhands", "perplexity", "bounded autonomy", "masking", "proteus", "zerokey", "monospend")):
        return {"name": "query_knowledge", "args": {"query": clean_text, "hops": 1}}

    return None


async def _create_completion(**kwargs):
    """Call chat completions preferring non-thinking fast mode, falling back if unsupported."""
    try:
        return await client.chat.completions.create(reasoning_effort="none", **kwargs)
    except Exception as exc:
        msg = str(exc).lower()
        if "reasoning_effort" in msg or "unrecognized" in msg or "invalid" in msg:
            return await client.chat.completions.create(**kwargs)
        raise


async def handle_text_query(text: str, session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Executes a typed query through Groq's qwen/qwen3.8-27b model,
    using synchronized conversation context from session_manager.
    """
    clean_text = (text or "").strip()
    if not clean_text:
        return {"response": "Please provide a query.", "tools_called": []}

    sess_key = session_id or "default_session"

    # 1. Retrieve unified context from canonical session manager
    prior_turns = session_manager.get_turns(sess_key, limit=MAX_SESSION_TURNS * 2)

    history: List[Dict[str, Any]] = [
        {"role": "system", "content": TEXT_SYSTEM_PROMPT}
    ]
    for turn in prior_turns:
        history.append({
            "role": turn.get("role", "user"),
            "content": turn.get("content", "")
        })
    history.append({"role": "user", "content": clean_text})

    tools_called: List[str] = []
    okf_nodes_retrieved: List[str] = []
    final_response = ""
    t0 = time.perf_counter()

    try:
        # Step 1: Initial call to Groq
        response = await _create_completion(
            model=GROQ_MODEL,
            messages=history,
            tools=TEXT_TOOLS,
            tool_choice="auto",
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS_TOOL,
        )

        message = response.choices[0].message
        tool_calls = getattr(message, "tool_calls", None)

        if tool_calls:
            clean_tool_calls = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    }
                }
                for tc in tool_calls
            ]
            history.append({
                "role": "assistant",
                "content": _clean_model_text(message.content) or None,
                "tool_calls": clean_tool_calls,
            })

            # Step 2: Execute each tool call
            for t_call in tool_calls:
                func_name = t_call.function.name
                tools_called.append(func_name)
                try:
                    args = json.loads(t_call.function.arguments)
                except Exception:
                    args = {}

                tool_result = await execute_text_tool(func_name, args, sess_key)
                if isinstance(tool_result, dict):
                    for nid in tool_result.pop("_okf_ids", []) or []:
                        if nid not in okf_nodes_retrieved:
                            okf_nodes_retrieved.append(nid)

                history.append({
                    "role": "tool",
                    "tool_call_id": t_call.id,
                    "content": json.dumps(tool_result)
                })

            # Step 3: Follow-up call for natural language synthesis
            follow_up = await _create_completion(
                model=GROQ_MODEL,
                messages=history,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS_RESPONSE,
            )
            final_response = _clean_model_text(follow_up.choices[0].message.content)
        else:
            raw_content = _clean_model_text(message.content)
            lower_content = raw_content.lower()
            is_refusal = any(
                phrase in lower_content
                for phrase in (
                    "only answer questions about pradeep",
                    "only help with pradeep",
                    "can't help with",
                    "cannot help with",
                    "cannot write",
                    "can't write",
                    "outside my scope",
                    "not a general-purpose assistant",
                )
            )
            fallback_tool = None if is_refusal else _infer_deterministic_tool(clean_text)
            if fallback_tool:
                func_name = fallback_tool["name"]
                args = fallback_tool["args"]
                tools_called.append(func_name)
                tool_result = await execute_text_tool(func_name, args, sess_key)
                if isinstance(tool_result, dict):
                    for nid in tool_result.pop("_okf_ids", []) or []:
                        if nid not in okf_nodes_retrieved:
                            okf_nodes_retrieved.append(nid)
                synthetic_id = f"call_{func_name}_fallback"
                history.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": synthetic_id,
                        "type": "function",
                        "function": {
                            "name": func_name,
                            "arguments": json.dumps(args),
                        }
                    }],
                })
                history.append({
                    "role": "tool",
                    "tool_call_id": synthetic_id,
                    "content": json.dumps(tool_result),
                })
                follow_up = await _create_completion(
                    model=GROQ_MODEL,
                    messages=history,
                    temperature=TEMPERATURE,
                    max_tokens=MAX_TOKENS_RESPONSE,
                )
                final_response = _clean_model_text(follow_up.choices[0].message.content)
            else:
                final_response = raw_content

        if not final_response:
            final_response = "Done — I have pulled that up on screen for you."

        # Step 4: Synchronize turns back into canonical session memory
        session_manager.add_turn(sess_key, role="user", content=clean_text, source="text")
        session_manager.add_turn(sess_key, role="assistant", content=final_response, source="text", tools_called=tools_called)

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        trace_payload = {
            "track": "text",
            "model": GROQ_MODEL,
            "latency_ms": latency_ms,
            "tools_called": tools_called,
            "okf_nodes_retrieved": okf_nodes_retrieved,
            "state": "complete",
        }

        # Step 5: Broadcast trace, assistant text & turn completion strictly to this session
        await connection_registry.broadcast_to_session(sess_key, {
            "type": "trace_update",
            "trace": trace_payload
        })
        await connection_registry.broadcast_to_session(sess_key, {
            "type": "assistant",
            "text": final_response
        })
        await connection_registry.broadcast_to_session(sess_key, {
            "type": "turn_complete"
        })

        return {
            "response": final_response,
            "tools_called": tools_called,
            "trace": trace_payload,
            "session_id": sess_key
        }

    except Exception as exc:
        print(f"[TEXT_AGENT_ERROR] {exc}")
        err_msg = "I encountered an issue processing that query. Please try again or engage the voice session."
        await connection_registry.broadcast_to_session(sess_key, {"type": "assistant", "text": err_msg})
        await connection_registry.broadcast_to_session(sess_key, {"type": "turn_complete"})
        return {
            "response": err_msg,
            "tools_called": tools_called,
            "error": "internal_error",
            "session_id": sess_key
        }
