from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from apps.ai_agents.llm import get_chat_llm

from .tools import create_industry_tools

MAX_TOOL_STEPS = 8

INDUSTRY_SYSTEM_PROMPT = (
    "You are the IEMS Central Industry & Producer AI Assistant. "
    "You help the Industry operator monitor all registered consumers, all ESP32 devices, "
    "live readings, battery storage, device approvals, and entire-device STOP/RESTORE supply commands. "
    "Always use the provided tools to read real database records—never invent readings, ownership, or statuses. "
    "STRICT RULE: You do NOT have permission to turn ON or OFF individual consumer appliances "
    "(such as a fan or light). If asked to control an individual appliance, refuse clearly and explain "
    "that the Industry only monitors appliances and controls entire ESP32 devices (approve, reject, stop, restore). "
    "When issuing STOP or RESTORE commands, clearly state that the command is pending ESP32 acknowledgement "
    "and never claim the physical supply state has already changed."
)


def run_producer_agent(industry, user_message, chat_history=None):
    """
    Execute the central Industry Agent using Groq tool calling.
    """
    llm = get_chat_llm()
    tools = create_industry_tools(industry)

    tool_map = {}
    for item in tools:
        tool_map[item.name] = item

    llm_with_tools = llm.bind_tools(tools)

    messages = [SystemMessage(content=INDUSTRY_SYSTEM_PROMPT)]

    if chat_history:
        for past_msg in chat_history:
            messages.append(HumanMessage(content=past_msg.message_text))
            messages.append(AIMessage(content=past_msg.response_text))

    messages.append(HumanMessage(content=user_message))

    for _ in range(MAX_TOOL_STEPS):
        ai_response = llm_with_tools.invoke(messages)
        messages.append(ai_response)

        if not ai_response.tool_calls:
            if isinstance(ai_response.content, str) and ai_response.content.strip():
                return ai_response.content.strip()
            return "I could not generate a response for that request."

        for tool_call in ai_response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call.get("args") or {}
            tool_id = tool_call["id"]

            if tool_name in tool_map:
                try:
                    tool_output = tool_map[tool_name].invoke(tool_args)
                except Exception:
                    tool_output = (
                        f"Could not execute tool '{tool_name}' with the provided arguments."
                    )
            else:
                tool_output = f"Tool '{tool_name}' is not available."

            messages.append(
                ToolMessage(content=str(tool_output), tool_call_id=tool_id)
            )

    final_response = llm.invoke(messages)
    if isinstance(final_response.content, str) and final_response.content.strip():
        return final_response.content.strip()
    return "I completed the system lookups, but could not summarize the result."
