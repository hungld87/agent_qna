import json
from app.core.llm import llm
from app.memory.ltm import load_memory
from app.core.logger import get_logger
from app.tools.mcp_client import list_tools, tool_names

logger = get_logger("agent.planner")


_FRESHNESS_KEYWORDS = ["moi nhat", "mới nhất", "latest", "tin tuc", "tin tức", "news", "hien tai", "hiện tại", "current", "trend", "today", "hom nay", "hôm nay"]
_INTERNAL_DOMAIN_HINTS = [
    "tai lieu",
    "knowledge",
    "knowledge graph",
    "graph rag",
    "graph_rag",
    "noi bo",
    "du lieu noi bo",
    "folder",
    "drive",
    "pdf",
    "doc",
    "txt",
    "file",
    "van ban",
]


def _extract_observations(history):
    observations = []
    for item in history or []:
        if isinstance(item, dict) and item.get("type") == "observation":
            data = item.get("data")
            if isinstance(data, dict):
                observations.append(data)
    return observations


def _latest_search_results(history):
    for obs in reversed(_extract_observations(history)):
        if obs.get("type") != "search":
            continue
        data = obs.get("data", {})
        if isinstance(data, dict):
            results = data.get("results", [])
            if isinstance(results, list):
                return [item for item in results if isinstance(item, dict)]
    return []


def _opened_urls(history):
    urls = set()
    for obs in _extract_observations(history):
        if obs.get("type") == "open_url" and obs.get("url"):
            urls.add(obs.get("url"))
    return urls


def _has_web_evidence(history):
    has_search_results = False
    has_open_content = False
    has_summary = False

    for obs in _extract_observations(history):
        obs_type = obs.get("type")
        if obs_type == "search":
            data = obs.get("data", {})
            results = data.get("results", []) if isinstance(data, dict) else []
            has_search_results = has_search_results or bool(results)
        elif obs_type == "open_url":
            content = obs.get("content")
            has_open_content = has_open_content or bool(obs.get("ok") and isinstance(content, str) and content.strip())
        elif obs_type == "summarize":
            summary = obs.get("summary")
            has_summary = has_summary or bool(isinstance(summary, str) and summary.strip())

    return has_search_results and (has_open_content or has_summary)


def _extract_json(text: str):
    text = text.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()

    return json.loads(text)


def _compact_history(history, max_items: int = 8):
    compact = []
    for item in history[-max_items:]:
        if isinstance(item, dict):
            encoded = json.dumps(item, ensure_ascii=False)
            compact.append(encoded[:1500])
        else:
            compact.append(str(item)[:1500])
    return compact


def _is_freshness_query(text: str) -> bool:
    lowered = (text or "").lower()
    return any(k in lowered for k in _FRESHNESS_KEYWORDS)


def _is_internal_domain_query(text: str) -> bool:
    lowered = (text or "").lower()
    return any(k in lowered for k in _INTERNAL_DOMAIN_HINTS)


def _prefer_kg_action(user_input: str, discovered_tool_names: list[str]) -> dict | None:
    available = set(discovered_tool_names)
    if "kg_answer" in available:
        return {
            "action": "kg_answer",
            "input": user_input,
            "reason": "internal_domain_prefer_kg_answer",
            "goal_status": "need_more_data",
        }
    if "kg_search_chunks" in available:
        return {
            "action": "kg_search_chunks",
            "input": user_input,
            "reason": "internal_domain_fallback_kg_search",
            "goal_status": "need_more_data",
        }
    return None


def _choose_recovery_action(state):
    last_tool = state.get("last_tool")
    user_input = state.get("input", "")
    last_obs = state.get("observation")
    history = state.get("history", [])
    tried_urls = _opened_urls(history)
    recent_results = _latest_search_results(history)

    if last_tool == "search" and isinstance(last_obs, dict):
        search_data = last_obs.get("data", {})
        results = search_data.get("results", []) if isinstance(search_data, dict) else []
        for item in results:
            if isinstance(item, dict) and item.get("url") and item["url"] not in tried_urls:
                return {
                    "action": "open_url",
                    "input": item["url"],
                    "reason": "need_more_data_after_search",
                    "goal_status": "need_more_data",
                }

    if last_tool == "open_url" and isinstance(last_obs, dict):
        content = last_obs.get("content", "")
        if isinstance(content, str) and content and content != "Cannot fetch URL":
            return {
                "action": "summarize",
                "input": content[:2500],
                "reason": "need_summary_after_open_url",
                "goal_status": "need_more_data",
            }

        for item in recent_results:
            url = item.get("url")
            if url and url not in tried_urls:
                return {
                    "action": "open_url",
                    "input": url,
                    "reason": "retry_with_alternate_search_result",
                    "goal_status": "need_more_data",
                }

        if recent_results:
            snippet_lines = []
            for item in recent_results[:3]:
                title = item.get("title") or "Khong xac dinh"
                content_snippet = item.get("content") or "Khong co mo ta"
                snippet_lines.append(f"Title: {title}\nSnippet: {content_snippet}")
            return {
                "action": "summarize",
                "input": "\n\n".join(snippet_lines),
                "reason": "summarize_search_snippets_when_open_fails",
                "goal_status": "need_more_data",
            }

    return {
        "action": "search",
        "input": user_input,
        "reason": "default_recovery_search",
        "goal_status": "need_more_data",
    }

def planner(state):
    logger.info("=" * 60)
    logger.info("[PLANNER] Nhận yêu cầu: %s", state["input"])
    logger.info("[PLANNER] Bước hiện tại: %s / %s", state.get("current_step", 0), state.get("max_steps", 5))

    logger.info("[PLANNER-DEBUG] About to load memory with user_id=%s, conversation_id=%s", 
                state.get("user_id", "default-user"), state.get("conversation_id", "default-conversation"))
    try:
        memories = load_memory(
            state["input"],
            user_id=state.get("user_id", "default-user"),
            conversation_id=state.get("conversation_id", "default-conversation"),
        )
        logger.info("[PLANNER-DEBUG] Memory loaded successfully: %d items", len(memories))
    except Exception as exc:
        logger.exception("[PLANNER-DEBUG] Exception in load_memory: %s", exc)
        memories = []
    
    logger.info("[PLANNER-DEBUG] About to compact history")
    try:
        compact_history = _compact_history(state["history"])
        logger.info("[PLANNER-DEBUG] History compacted: %d items", len(compact_history))
    except Exception as exc:
        logger.exception("[PLANNER-DEBUG] Exception in _compact_history: %s", exc)
        compact_history = []
    
    logger.info("[PLANNER-DEBUG] About to JSON encode memories")
    try:
        compact_memories = json.dumps(memories, ensure_ascii=False)
        logger.info("[PLANNER-DEBUG] Memories JSON encoded: %d chars", len(compact_memories))
    except Exception as exc:
        logger.exception("[PLANNER-DEBUG] Exception in JSON encode: %s", exc)
        compact_memories = "[]"

    discovered_tools = []
    discovered_tool_names = []
    try:
        discovered_tools = list_tools()
        discovered_tool_names = tool_names()
        logger.info(
            "[PLANNER] MCP tools discovered | count=%s names=%s",
            len(discovered_tool_names),
            discovered_tool_names,
        )
    except Exception as exc:
        logger.warning("[PLANNER] MCP tool discovery failed: %s", exc)

    if discovered_tools:
        tool_lines = []
        for item in discovered_tools:
            name = item.get("name", "")
            desc = item.get("description", "")
            tool_lines.append(f"- {name}: {desc}")
        tools_block = "\n".join(tool_lines)
    else:
        tools_block = "- search(query): find fresh web results and URLs\n- open_url(url): fetch web page text\n- summarize(content): summarize fetched content"

    prompt = f"""
You are a planning agent that decides ONLY the next tool step.

Available tools:
{tools_block}
- finish(input): stop tool loop when enough info is already collected

Planning rules:
1) Choose one next action only.
2) Prefer a discovered tool when it clearly matches user intent.
3) Use search-like tools when user asks for latest/current/news information.
3.1) For internal/domain knowledge questions (knowledge graph, indexed docs, company/internal docs), prioritize kg_answer or kg_search_chunks before web search.
4) Do not choose finish if required evidence/content has not been collected yet.
5) Prefer continuing tool use over early finish for information-seeking tasks.
6) Return strict JSON only, no markdown/code fences.
7) Include goal_status:
    - need_more_data: if another tool call is still needed
    - ready_to_finish: only when final answer can be produced now
8) When search results contain published_at/date, prioritize the newest result by datetime.
9) For "latest" requests, choose one specific result that is most relevant.
10) If relevant memory already contains enough factual context for the user's request, prefer using that memory and choose finish.
11) If memory is only partially relevant or outdated for the request, continue with tools to get fresher data.

User question: {state['input']}

Memory:
{compact_memories}

History:
{compact_history}

Last tool:
{state.get('last_tool')}

Last observation:
{state.get('observation')}

Return JSON:
{{
    "action": "one available tool name or finish",
    "input": "string or object arguments",
    "reason": "why",
    "goal_status": "need_more_data | ready_to_finish"
}}
"""

    try:
        logger.info("[PLANNER-DEBUG] About to invoke LLM with prompt length=%d chars", len(prompt))
        llm_response = llm.invoke(prompt)
        logger.info("[PLANNER-DEBUG] LLM invoke completed successfully")
        response = getattr(llm_response, "content", str(llm_response))
        logger.info("[PLANNER-DEBUG] LLM response extracted: %s", response[:150])
    except Exception as exc:
        logger.exception("[PLANNER-DEBUG] Exception in LLM invoke: %s", exc)
        response = '{"action": "finish", "input": "fallback", "reason": "llm_error"}'

    logger.info("[PLANNER-DEBUG] About to parse JSON from LLM response")
    try:
        parsed = _extract_json(response)
        logger.info("[PLANNER-DEBUG] JSON parsed successfully: action=%s", parsed.get("action"))
    except Exception as exc:
        logger.exception("[PLANNER-DEBUG] Exception in JSON parsing: %s", exc)
        parsed = {
            "action": "search",
            "input": state["input"],
            "reason": "planner_json_parse_error",
            "goal_status": "need_more_data",
        }

    fallback_actions = {"search", "open_url", "summarize"}
    allowed_actions = set(discovered_tool_names) | fallback_actions | {"finish"}
    if parsed.get("action") not in allowed_actions:
        parsed = _choose_recovery_action(state)

    user_input = state.get("input", "")
    is_internal_query = _is_internal_domain_query(user_input)
    is_fresh_query = _is_freshness_query(user_input)

    # Deterministic priority: internal-domain questions should hit KG tools first.
    if is_internal_query and not is_fresh_query:
        preferred = _prefer_kg_action(user_input, discovered_tool_names)
        if preferred:
            action = parsed.get("action")
            web_actions = {"search", "open_url", "summarize"}
            if action in web_actions or action == "finish":
                parsed = preferred

    # Fresh/current/news questions should stay on the web-retrieval path unless
    # the query is explicitly about internal knowledge sources.
    if is_fresh_query and not is_internal_query:
        web_actions = {"search", "open_url", "summarize"}
        if parsed.get("action") not in web_actions and not _has_web_evidence(state.get("history", [])):
            parsed = _choose_recovery_action(state)

    goal_status = parsed.get("goal_status")
    if goal_status not in {"need_more_data", "ready_to_finish"}:
        goal_status = "need_more_data" if parsed.get("action") != "finish" else "ready_to_finish"
        parsed["goal_status"] = goal_status

    if parsed.get("action") == "finish" and goal_status == "need_more_data":
        parsed = _choose_recovery_action(state)

    if parsed.get("action") != "finish" and parsed.get("goal_status") == "ready_to_finish":
        parsed["goal_status"] = "need_more_data"

    # Avoid finishing before any real web evidence has been collected for freshness/news requests.
    if parsed.get("action") == "finish" and is_fresh_query and not _has_web_evidence(state.get("history", [])):
        parsed = _choose_recovery_action(state)

    # Light safety guard: avoid finishing at first step for info-seeking requests.
    if (
        parsed.get("action") == "finish"
        and state.get("current_step", 0) == 0
        and any(k in state["input"].lower() for k in ["moi nhat", "latest", "tin tuc", "news", "tim", "find"])
    ):
        parsed = {
            "action": "search",
            "input": state["input"],
            "reason": "avoid_early_finish_for_info_request",
            "goal_status": "need_more_data",
        }

    # Additional hard guard: do not finish early for internal-domain questions when KG tool exists.
    if parsed.get("action") == "finish" and state.get("current_step", 0) == 0 and is_internal_query:
        preferred = _prefer_kg_action(user_input, discovered_tool_names)
        if preferred:
            parsed = preferred

    logger.info("[PLANNER] Quyết định action: %s", parsed["action"])
    logger.info("[PLANNER] Input cho tool: %s", parsed.get("input"))
    logger.info("[PLANNER] Lý do: %s", parsed.get("reason", "N/A"))
    logger.info("[PLANNER] goal_status: %s", parsed.get("goal_status"))
    logger.info("[PLANNER] So memory lien quan: %s", len(memories))

    return {
        "action": parsed["action"],
        "action_input": parsed["input"],
        "goal_status": parsed.get("goal_status"),
        "available_tools": discovered_tool_names,
        "history": state["history"] + [response]
    }