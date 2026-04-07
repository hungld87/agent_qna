from app.tools.search import search_tool
from app.tools.browser import open_url
from app.tools.summarize import summarize
from app.core.logger import get_logger
from app.tools.mcp_client import call_tool as mcp_call_tool, tool_names as mcp_tool_names
import json

logger = get_logger("agent.executor")


def _normalize_mcp_args(action: str, action_input):
    if isinstance(action_input, dict):
        return action_input

    # Convenience mapping for string inputs.
    if action == "search":
        return {"query": str(action_input)}
    if action == "parser":
        return {"file_path": str(action_input)}
    if action == "kg_answer":
        return {"question": str(action_input)}
    if action == "kg_search_chunks":
        return {"query": str(action_input)}
    if action == "kg_find_entities":
        return {"keyword": str(action_input)}
    if action == "kg_entity_context":
        return {"entity_names": [str(action_input)]}
    if action == "kg_health":
        return {}

    return {"input": action_input}


def _extract_mcp_text(content_items):
    texts = []
    for item in content_items or []:
        if isinstance(item, dict):
            text = item.get("text")
            if isinstance(text, str) and text.strip():
                texts.append(text.strip())
    return "\n\n".join(texts)


def _try_parse_json(text: str):
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        return json.loads(text)
    except Exception:
        return None

def tool_executor(state):
    action = state["action"]
    inp = state["action_input"]

    logger.info("[EXECUTOR] Gọi tool: %s | Input: %s", action, inp)

    discovered = set(state.get("available_tools") or [])
    if not discovered:
        try:
            discovered = set(mcp_tool_names())
        except Exception:
            discovered = set()

    if action in discovered:
        try:
            args = _normalize_mcp_args(action, inp)
            result = mcp_call_tool(action, args)
            text = _extract_mcp_text(result.get("content", []))
            parsed_text = _try_parse_json(text)
            logger.info("[EXECUTOR] Kết quả MCP tool %s: %s", action, str(result)[:300])

            if action == "search" and isinstance(parsed_text, dict):
                return {
                    "observation": {
                        "type": "search",
                        "query": args.get("query", inp),
                        "data": parsed_text,
                    },
                    "last_tool": action,
                }

            return {
                "observation": {
                    "type": "mcp_tool",
                    "tool": action,
                    "arguments": args,
                    "is_error": result.get("is_error", False),
                    "content": result.get("content", []),
                    "text": text,
                },
                "last_tool": action,
            }
        except Exception as exc:
            logger.exception("[EXECUTOR] MCP tool call failed for %s: %s", action, exc)
            return {
                "observation": {
                    "type": "mcp_tool",
                    "tool": action,
                    "is_error": True,
                    "message": str(exc),
                },
                "last_tool": action,
            }

    if action == "search":
        result = search_tool(inp)
        logger.info("[EXECUTOR] Kết quả search: %s", str(result)[:300])
        return {
            "observation": {
                "type": "search",
                "query": inp,
                "data": result,
            },
            "last_tool": "search",
        }

    elif action == "open_url":
        result = open_url(inp)
        logger.info("[EXECUTOR] Kết quả open_url: %s", str(result)[:300])
        return {
            "observation": {
                "type": "open_url",
                "url": inp,
                "ok": result != "Cannot fetch URL",
                "content": result,
            },
            "last_tool": "open_url",
        }

    elif action == "summarize":
        result = summarize(inp)
        logger.info("[EXECUTOR] Kết quả summarize: %s", str(result)[:300])
        return {
            "observation": {
                "type": "summarize",
                "summary": result,
            },
            "last_tool": "summarize",
        }

    logger.warning("[EXECUTOR] Không tìm thấy tool cho action: %s", action)
    return {
        "observation": {
            "type": "unknown",
            "message": "no action",
        },
        "last_tool": "unknown",
    }