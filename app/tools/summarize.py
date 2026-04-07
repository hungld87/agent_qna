from app.core.llm import llm

def summarize(content: str):
    prompt = f"Summarize:\n{content}"
    try:
        response = llm.invoke(prompt)
        return getattr(response, "content", str(response))
    except Exception:
        return "Khong the tom tat noi dung do loi ket noi LLM."