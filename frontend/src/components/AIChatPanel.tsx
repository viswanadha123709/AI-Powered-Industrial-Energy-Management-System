import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { extractApiErrors } from '../services/api';
import {
  fetchConversationMessages,
  fetchConversations,
  sendChatMessage,
} from '../services/aiService';
import type { ChatConversation, ChatMessage } from '../types/ai';
import type { UserRole } from '../types/auth';
import { formatDateTime } from '../utils/formatters';
import { ErrorBanner, LoadingState } from './PageStateBanner';

interface AIChatPanelProps {
  role: UserRole;
}

const CUSTOMER_SUGGESTIONS = [
  'Show my appliances.',
  'Show my live voltage and current.',
  'How much energy have I consumed today?',
  'Do I have any active alerts?',
];

const INDUSTRY_SUGGESTIONS = [
  'Show all registered consumers.',
  'Show all unapproved devices.',
  'Show all online devices.',
  'Show the battery status.',
];

export function AIChatPanel({ role }: AIChatPanelProps) {
  const [conversations, setConversations] = useState<ChatConversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<number | null>(
    null
  );
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');

  const [isLoadingConversations, setIsLoadingConversations] = useState(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const suggestions =
    role === 'industry' ? INDUSTRY_SUGGESTIONS : CUSTOMER_SUGGESTIONS;

  const loadConversations = useCallback(async () => {
    setIsLoadingConversations(true);
    try {
      const list = await fetchConversations();
      setConversations(list);
    } catch (error) {
      setErrors(extractApiErrors(error));
    } finally {
      setIsLoadingConversations(false);
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  const handleSelectConversation = async (conversationId: number) => {
    setActiveConversationId(conversationId);
    setIsLoadingMessages(true);
    setErrors([]);
    try {
      const list = await fetchConversationMessages(conversationId);
      setMessages(list);
    } catch (error) {
      setErrors(extractApiErrors(error));
    } finally {
      setIsLoadingMessages(false);
    }
  };

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setMessages([]);
    setErrors([]);
  };

  const submitMessage = async (textToSend: string) => {
    const trimmed = textToSend.trim();
    if (!trimmed || isSending) return;

    setErrors([]);
    setIsSending(true);

    try {
      const res = await sendChatMessage({
        message: trimmed,
        ...(activeConversationId ? { conversation_id: activeConversationId } : {}),
      });

      setInputText('');
      setActiveConversationId(res.conversation_id);

      const [updatedConversations, updatedMessages] = await Promise.all([
        fetchConversations(),
        fetchConversationMessages(res.conversation_id),
      ]);
      setConversations(updatedConversations);
      setMessages(updatedMessages);
    } catch (error) {
      setErrors(extractApiErrors(error));
    } finally {
      setIsSending(false);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await submitMessage(inputText);
  };

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          {role === 'industry'
            ? 'Ask the Industry AI Assistant to monitor consumers, inspect devices, check battery storage, approve devices, or issue device-level STOP/RESTORE commands.'
            : 'Ask the Consumer AI Assistant about your appliances, live sensor telemetry, daily/monthly energy consumption, alerts, or permitted ON/OFF commands.'}
        </p>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={handleNewConversation}
        >
          + New Conversation
        </button>
      </div>

      <ErrorBanner errors={errors} />

      <div className="ai-chat-shell">
        <aside className="panel-card ai-history-pane" aria-label="Chat history">
          <div className="panel-card-header">
            <h2 className="panel-card-title">Conversations</h2>
          </div>

          {isLoadingConversations ? (
            <LoadingState message="Loading history..." />
          ) : conversations.length === 0 ? (
            <div className="empty-state compact">
              No saved conversations yet. Send a message to begin.
            </div>
          ) : (
            <div className="ai-conv-list">
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  className={`ai-conv-item ${
                    activeConversationId === conv.id ? 'active' : ''
                  }`}
                  onClick={() => void handleSelectConversation(conv.id)}
                >
                  <span className="ai-conv-title">{conv.title}</span>
                  <span className="ai-conv-date">
                    {formatDateTime(conv.updated_at)}
                  </span>
                </button>
              ))}
            </div>
          )}
        </aside>

        <section className="panel-card ai-thread-pane" aria-label="AI chat thread">
          <div className="ai-suggestions">
            {suggestions.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="btn btn-secondary btn-xs"
                disabled={isSending}
                onClick={() => void submitMessage(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>

          <div className="ai-messages-box">
            {isLoadingMessages ? (
              <LoadingState message="Loading messages..." />
            ) : messages.length === 0 ? (
              <div className="empty-state compact">
                Ask a question below or pick a quick prompt above. All answers
                come directly from live PostgreSQL records via role-isolated
                backend tools.
              </div>
            ) : (
              messages.map((msg) => (
                <div key={msg.id} className="ai-turn">
                  <div className="ai-bubble ai-bubble-user">
                    <span className="ai-bubble-role">You</span>
                    <p>{msg.message_text}</p>
                  </div>
                  <div className="ai-bubble ai-bubble-bot">
                    <span className="ai-bubble-role">
                      {role === 'industry' ? 'Industry Agent' : 'Consumer Agent'}
                    </span>
                    <pre className="ai-response-text">{msg.response_text}</pre>
                  </div>
                </div>
              ))
            )}
          </div>

          <form className="ai-compose-form" onSubmit={handleSubmit}>
            <input
              type="text"
              className="form-input"
              placeholder={
                role === 'industry'
                  ? 'e.g., Approve ESP001, Stop ESP002, or Show unapproved devices...'
                  : 'e.g., Show my appliances, Turn OFF Cooling Fan...'
              }
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              disabled={isSending}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isSending || !inputText.trim()}
            >
              {isSending ? 'Thinking...' : 'Send'}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
