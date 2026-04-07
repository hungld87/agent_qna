from app.core.llm import llm
from app.core.logger import get_logger

logger = get_logger("agent.finalizer")


def _extract_observations(history):
    observations = []
    for item in history:
        if isinstance(item, dict) and item.get("type") == "observation":
            data = item.get("data")
            if isinstance(data, dict):
                observations.append(data)
    return observations


def _build_direct_answer(state):
    observations = _extract_observations(state.get("history", []))

    search_obs = None
    open_obs = None
    summarize_obs = None

    for obs in observations:
        if obs.get("type") == "search":
            search_obs = obs
        elif obs.get("type") == "open_url":
            open_obs = obs
        elif obs.get("type") == "summarize":
            summarize_obs = obs

    if not (search_obs and summarize_obs):
        return None

    data = search_obs.get("data", {})
    results = data.get("results", []) if isinstance(data, dict) else []

    selected = None
    opened_url = open_obs.get("url") if isinstance(open_obs, dict) else None
    if opened_url:
        for r in results:
            if isinstance(r, dict) and r.get("url") == opened_url:
                selected = r
                break

    if selected is None and results:
        selected = results[0] if isinstance(results[0], dict) else None

    title = selected.get("title") if isinstance(selected, dict) else None
    url = selected.get("url") if isinstance(selected, dict) else opened_url
    published_at = selected.get("published_at") if isinstance(selected, dict) else None
    summary = summarize_obs.get("summary")

    if not summary:
        snippet = selected.get("content") if isinstance(selected, dict) else None
        if not snippet:
            return None
        return (
            "Da tim thay ket qua web lien quan nhat cho cau hoi cua ban:\n\n"
            f"- Tieu de: {title or 'Khong xac dinh'}\n"
            f"- Thoi gian: {published_at or 'Khong co trong ket qua search'}\n"
            f"- Link: {url or 'Khong xac dinh'}\n\n"
            f"Tom tat nhanh tu snippet tim kiem:\n{snippet}"
        )

    return (
        "Da tim va tom tat 1 bai viet moi nhat ve chu de ban yeu cau:\n\n"
        f"- Tieu de: {title or 'Khong xac dinh'}\n"
        f"- Thoi gian: {published_at or 'Khong co trong ket qua search'}\n"
        f"- Link: {url or 'Khong xac dinh'}\n\n"
        f"Tom tat:\n{summary}"
    )

def final_answer(state):
    logger.info("[FINALIZER] Tổng hợp câu trả lời cuối sau %s bước", state.get("current_step", "?"))

    direct_answer = _build_direct_answer(state)
    if direct_answer:
        logger.info("[FINALIZER] Dùng direct answer từ structured observations")
        logger.info("[FINALIZER] Câu trả lời cuối: %s", direct_answer[:300])
        logger.info("=" * 60)
        return {"final_answer": direct_answer}

    prompt = f"""
Question: {state['input']}

History:
{state['history']}

Give final answer:
"""

    try:
        llm_response = llm.invoke(prompt)
        answer = getattr(llm_response, "content", str(llm_response))
    except Exception as exc:
        logger.exception("[FINALIZER] LLM invoke lỗi: %s", exc)
        answer = "Xin lỗi, hệ thống đang gặp lỗi khi tổng hợp câu trả lời. Vui lòng thử lại sau."

    logger.info("[FINALIZER] Câu trả lời cuối: %s", answer[:300])
    logger.info("=" * 60)

    return {"final_answer": answer}