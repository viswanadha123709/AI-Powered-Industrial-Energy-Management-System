import api from './api';
import type {
  ChatConversation,
  ChatMessage,
  SendChatPayload,
  SendChatResponse,
} from '../types/ai';

const BASE = '/api/ai';

export async function sendChatMessage(
  payload: SendChatPayload
): Promise<SendChatResponse> {
  const { data } = await api.post<SendChatResponse>(`${BASE}/chat/`, payload);
  return data;
}

export async function fetchConversations(): Promise<ChatConversation[]> {
  const { data } = await api.get<ChatConversation[]>(`${BASE}/conversations/`);
  return Array.isArray(data) ? data : [];
}

export async function fetchConversationMessages(
  conversationId: number
): Promise<ChatMessage[]> {
  const { data } = await api.get<ChatMessage[]>(
    `${BASE}/conversations/${conversationId}/messages/`
  );
  return Array.isArray(data) ? data : [];
}
