from app.core.logger import get_logger

logger = get_logger("agent.reflector")

def reflect(state):
    history = state["history"]
    obs = state.get("observation", "")

    logger.info("[REFLECTOR] Observation nhận được: %s", str(obs)[:300])

    history.append({"type": "observation", "data": obs})
    next_step = state["current_step"] + 1

    logger.info("[REFLECTOR] Chuyển sang bước %s", next_step)

    return {
        "history": history,
        "current_step": next_step
    }