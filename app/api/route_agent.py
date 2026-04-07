from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from app.agent.graph import build_graph
from app.memory.ltm import list_memories, save_memory
from app.core.logger import get_logger

router = APIRouter()
graph = build_graph()
logger = get_logger("api.route_agent")

class AgentRequest(BaseModel):
    input: str
    user_id: str = "default-user"
    conversation_id: str = "default-conversation"

@router.post("/run")
def run_agent(req: AgentRequest):
    result = graph.invoke({
        "input": req.input,
        "user_id": req.user_id,
        "conversation_id": req.conversation_id,
        "history": [],
        "current_step": 0,
        "max_steps": 5
    })

    final_answer = result.get("final_answer")
    if final_answer:
        save_memory(
            question=req.input,
            final_answer=final_answer,
            history=result.get("history"),
            user_id=req.user_id,
            conversation_id=req.conversation_id,
        )
        logger.info(
            "[API] Saved memory for user_id=%s conversation_id=%s",
            req.user_id,
            req.conversation_id,
        )

    return result


@router.get("/memory")
def get_memory(user_id: str, conversation_id: Optional[str] = None, limit: int = 20):
    memories = list_memories(
        user_id=user_id,
        conversation_id=conversation_id,
        limit=limit,
    )
    return {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "count": len(memories),
        "items": memories,
    }