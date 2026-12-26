export interface ChatConversation {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  conversation: number;
  message_text: string;
  response_text: string;
  created_at: string;
}

export interface SendChatPayload {
  message: string;
  conversation_id?: number;
}

export interface SendChatResponse {
  conversation_id: number;
  response: string;
}
