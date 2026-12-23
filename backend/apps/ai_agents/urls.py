from django.urls import path

from . import views

urlpatterns = [
    path("chat/", views.chat_with_agent, name="ai-chat"),
    path("conversations/", views.list_conversations, name="ai-conversations"),
    path(
        "conversations/<int:conversation_id>/messages/",
        views.list_conversation_messages,
        name="ai-conversation-messages",
    ),
]
