from typing import TypedDict, List, Optional, Any

class AgentState(TypedDict):
    input: str
    user_id: str
    conversation_id: str
    history: List[Any]
    current_step: int
    max_steps: int

    action: Optional[str]
    action_input: Optional[str]

    observation: Optional[Any]
    last_tool: Optional[str]
    goal_status: Optional[str]
    available_tools: Optional[List[str]]

    final_answer: Optional[str]