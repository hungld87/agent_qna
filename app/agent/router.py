from app.core.logger import get_logger

logger = get_logger("agent.router")

def route(state):
    if state["current_step"] >= state["max_steps"]:
        logger.info("[ROUTER] Đã đạt max_steps (%s) → chuyển sang FINAL", state["max_steps"])
        return "final"

    if state["action"] == "finish":
        logger.info("[ROUTER] Action là 'finish' → chuyển sang FINAL")
        return "final"

    logger.info("[ROUTER] Tiếp tục → chuyển sang TOOL (%s)", state["action"])
    return "tool"