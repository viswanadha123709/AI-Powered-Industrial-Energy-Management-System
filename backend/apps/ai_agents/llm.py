import os

from langchain_groq import ChatGroq

GROQ_MODEL_NAME = "openai/gpt-oss-120b"


def get_chat_llm():
    """Create and return the shared Groq ChatGroq LLM instance."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not configured in the backend .env file.")

    return ChatGroq(
        model=GROQ_MODEL_NAME,
        temperature=0,
        api_key=api_key,
    )
