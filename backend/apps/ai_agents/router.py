from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import Customer, Industry
from apps.ai_agents.consumer_agent.agent import run_consumer_agent
from apps.ai_agents.producer_agent.agent import run_producer_agent


def get_user_role_and_profile(user):
    """
    Identify the user's role strictly from the authenticated Django user.
    Never allow the AI model to choose or override the user role.
    """
    customer = Customer.objects.filter(user=user).first()
    if customer is not None:
        return "customer", customer

    industry = Industry.objects.filter(user=user).first()
    if industry is not None:
        return "industry", industry

    return None, None


def route_user_message(user, message, chat_history=None):
    """Route an authenticated user's message to the matching role agent."""
    role, profile = get_user_role_and_profile(user)

    if role == "customer":
        return run_consumer_agent(profile, message, chat_history=chat_history)

    if role == "industry":
        return run_producer_agent(profile, message, chat_history=chat_history)

    raise PermissionDenied(
        "Only registered Customer or Industry accounts can use the AI assistant."
    )
