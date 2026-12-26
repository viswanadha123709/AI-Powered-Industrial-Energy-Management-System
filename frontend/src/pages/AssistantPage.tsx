import { AIChatPanel } from '../components/AIChatPanel';
import { useAuth } from '../context/AuthContext';

export function AssistantPage() {
  const { role } = useAuth();
  return <AIChatPanel role={role === 'industry' ? 'industry' : 'customer'} />;
}
