import { apiFetch } from "@/lib/api";

export type CopilotScope = "project" | "all_projects";

export type CopilotSource = {
  kind: string;
  label: string;
  detail: string | null;
  document_id: string | null;
  filename: string | null;
  locator: string | null;
  project_id: string | null;
};

export type ProposedAction = {
  action_type: string;
  summary: string;
  payload: Record<string, unknown>;
  requires_confirmation: boolean;
};

export type CopilotMessage = {
  id: string;
  conversation_id: string;
  role: string;
  content: string;
  intent: string | null;
  sources: CopilotSource[];
  missing_information: string[];
  proposed_actions: ProposedAction[];
  created_at: string | null;
};

export type CopilotConversation = {
  id: string;
  owner_id: string;
  project_id: string | null;
  title: string | null;
  scope: CopilotScope;
  created_at: string | null;
  updated_at: string | null;
};

export type CopilotAskResponse = {
  conversation: CopilotConversation;
  user_message: CopilotMessage;
  assistant_message: CopilotMessage;
  intent: string;
  used_structured: boolean;
  used_rag: boolean;
};

export async function listSuggestions(
  token: string,
  projectId?: string,
): Promise<{ items: string[] }> {
  const q = projectId ? `?project_id=${projectId}` : "";
  return apiFetch(`/api/copilot/suggestions${q}`, { token });
}

export async function listConversations(
  token: string,
  projectId?: string,
): Promise<{ items: CopilotConversation[]; total: number }> {
  const q = projectId ? `?project_id=${projectId}` : "";
  return apiFetch(`/api/copilot/conversations${q}`, { token });
}

export async function createConversation(
  token: string,
  payload: {
    project_id?: string | null;
    scope: CopilotScope;
    title?: string;
  },
): Promise<CopilotConversation> {
  return apiFetch("/api/copilot/conversations", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export async function listMessages(
  token: string,
  conversationId: string,
): Promise<{ items: CopilotMessage[]; total: number }> {
  return apiFetch(`/api/copilot/conversations/${conversationId}/messages`, {
    token,
  });
}

export async function askCopilot(
  token: string,
  payload: {
    message: string;
    conversation_id?: string | null;
    project_id?: string | null;
    scope: CopilotScope;
  },
): Promise<CopilotAskResponse> {
  return apiFetch("/api/copilot/ask", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}
