"""Quick connectivity test for Azure OpenAI."""

from app.core.config import (
    AZURE_OPENAI_API_KEY,
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_API_VERSION,
    AZURE_OPENAI_DEPLOYMENT_NAME,
)
from app.core.llm import llm


def test_config():
    """Verify all required env vars are loaded."""
    missing = []
    for name, value in [
        ("AZURE_OPENAI_API_KEY", AZURE_OPENAI_API_KEY),
        ("AZURE_OPENAI_ENDPOINT", AZURE_OPENAI_ENDPOINT),
        ("AZURE_OPENAI_API_VERSION", AZURE_OPENAI_API_VERSION),
        ("AZURE_OPENAI_DEPLOYMENT_NAME", AZURE_OPENAI_DEPLOYMENT_NAME),
    ]:
        if not value:
            missing.append(name)

    if missing:
        print(f"[FAIL] Missing env vars: {', '.join(missing)}")
        return False

    print("[OK] Config loaded:")
    print(f"     Endpoint   : {AZURE_OPENAI_ENDPOINT}")
    print(f"     Deployment : {AZURE_OPENAI_DEPLOYMENT_NAME}")
    print(f"     API Version: {AZURE_OPENAI_API_VERSION}")
    print(f"     API Key    : {AZURE_OPENAI_API_KEY[:8]}...")
    return True


def test_connection():
    """Send a minimal request to Azure OpenAI and print the response."""
    print("\n[INFO] Sending test message to Azure OpenAI...")
    response = llm.invoke("Say hello in one sentence.")
    print(f"[OK] Response: {response.content}")
    return True


if __name__ == "__main__":
    if test_config():
        test_connection()
