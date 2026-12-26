from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from apps.ai_agents.llm import get_chat_llm

from .tools import create_consumer_tools

MAX_TOOL_STEPS = 8

CONSUMER_SYSTEM_PROMPT = (
    "You are the IEMS Consumer Energy Assistant. "
    "You help the authenticated customer monitor their own registered devices, appliances, "
    "live sensor readings, daily and monthly energy usage, alerts, and queue permitted "
    "appliance ON/OFF commands. "
    "Always use the provided tools to look up real database values. "
    "Never invent sensor readings, energy totals, bills, or appliance names. "
    "If a device is pending Industry approval, rejected, or has supply disabled by the Industry, "
    "explain that clearly and do not claim the appliance can be controlled. "
    "When turning an appliance ON or OFF, explain clearly that the command is pending "
    "ESP32 acknowledgement and never claim the appliance has already changed physical state."
)


def run_consumer_agent(customer, user_message, chat_history=None):
    """
    Execute the Consumer Agent for an authenticated Customer using Groq tool calling.
    """
    llm = get_chat_llm()
    tools = create_consumer_tools(customer)

    tool_map = {}
    for item in tools:
        tool_map[item.name] = item

    llm_with_tools = llm.bind_tools(tools)

    messages = [SystemMessage(content=CONSUMER_SYSTEM_PROMPT)]

    # Include recent turns from this conversation for continuity.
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

    # One final LLM call without tool calls if max tool steps were reached.
    final_response = llm.invoke(messages)
    if isinstance(final_response.content, str) and final_response.content.strip():
        return final_response.content.strip()
    return "I completed the tool lookups, but could not summarize the result."
