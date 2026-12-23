from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ChatConversation, ChatMessage
from .router import get_user_role_and_profile, route_user_message
from .serializers import (
    ChatConversationSerializer,
    ChatMessageSerializer,
    ChatRequestSerializer,
)

MAX_HISTORY_TURNS = 6


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def chat_with_agent(request):
    serializer = ChatRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    role, _ = get_user_role_and_profile(request.user)
    if role is None:
        return Response(
            {"error": "Only Customer or Industry users can access the AI assistant."},
            status=status.HTTP_403_FORBIDDEN,
        )

    user_message = serializer.validated_data["message"]
    conversation_id = serializer.validated_data.get("conversation_id")

    conversation = None
    chat_history = []
    if conversation_id is not None:
        conversation = get_object_or_404(
            ChatConversation,
            id=conversation_id,
            user=request.user,
        )
        recent_messages = list(
            conversation.messages.order_by("-created_at", "-id")[:MAX_HISTORY_TURNS]
        )
        recent_messages.reverse()
        chat_history = recent_messages

    try:
        ai_response = route_user_message(
            request.user,
            user_message,
            chat_history=chat_history,
        )
    except PermissionDenied:
        raise
    except ValueError as exc:
        return Response(
            {"error": str(exc)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    except Exception:
        return Response(
            {"error": "AI service is currently unavailable. Please try again later."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    with transaction.atomic():
        if conversation is None:
            conversation = ChatConversation.objects.create(
                user=request.user,
                title=user_message[:80],
            )
        else:
            conversation.save(update_fields=["updated_at"])

        ChatMessage.objects.create(
            conversation=conversation,
            message_text=user_message,
            response_text=ai_response,
        )

    return Response(
        {
            "conversation_id": conversation.id,
            "response": ai_response,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_conversations(request):
    conversations = ChatConversation.objects.filter(
        user=request.user
    ).order_by("-updated_at", "-id")
    serializer = ChatConversationSerializer(conversations, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_conversation_messages(request, conversation_id):
    conversation = get_object_or_404(
        ChatConversation,
        id=conversation_id,
        user=request.user,
    )
    messages = conversation.messages.order_by("created_at", "id")
    serializer = ChatMessageSerializer(messages, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)
