import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
} from "react";
import { useOutletContext, useParams } from "react-router-dom";

import { PageHeader } from "@/components/layout/PageHeader";
import { LoadingState, StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/features/auth/AuthContext";
import { ApiError } from "@/lib/api";
import {
  askCopilot,
  createConversation,
  listConversations,
  listMessages,
  listSuggestions,
  type CopilotConversation,
  type CopilotMessage,
  type CopilotScope,
} from "@/lib/copilot";
import { listProjects, type Project } from "@/lib/projects";
import { cn } from "@/lib/utils";

const ALL_PROJECTS = "__all__";

export function CopilotPage() {
  const params = useParams();
  const outlet = useOutletContext<{ project?: Project } | null>();
  const scopedProjectId = params.projectId || outlet?.project?.id;
  const { session } = useAuth();

  const [projects, setProjects] = useState<Project[]>([]);
  const [projectKey, setProjectKey] = useState(
    scopedProjectId || ALL_PROJECTS,
  );
  const [conversations, setConversations] = useState<CopilotConversation[]>(
    [],
  );
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CopilotMessage[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const scope: CopilotScope =
    projectKey === ALL_PROJECTS ? "all_projects" : "project";
  const projectId = projectKey === ALL_PROJECTS ? null : projectKey;

  const loadBootstrap = useCallback(async () => {
    if (!session?.access_token) return;
    setLoading(true);
    setError(null);
    try {
      const [projectResult, convs, tips] = await Promise.all([
        scopedProjectId
          ? Promise.resolve({ items: [] as Project[], total: 0 })
          : listProjects(session.access_token, { include_archived: false }),
        listConversations(
          session.access_token,
          scopedProjectId || undefined,
        ),
        listSuggestions(session.access_token, scopedProjectId || undefined),
      ]);
      if (!scopedProjectId) setProjects(projectResult.items);
      setConversations(convs.items);
      setSuggestions(tips.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load Copilot",
      );
    } finally {
      setLoading(false);
    }
  }, [session?.access_token, scopedProjectId]);

  useEffect(() => {
    void loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    if (scopedProjectId) setProjectKey(scopedProjectId);
  }, [scopedProjectId]);

  async function openConversation(id: string) {
    if (!session?.access_token) return;
    setConversationId(id);
    setError(null);
    try {
      const result = await listMessages(session.access_token, id);
      setMessages(result.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to load conversation",
      );
    }
  }

  async function onNewConversation() {
    if (!session?.access_token) return;
    setError(null);
    try {
      const created = await createConversation(session.access_token, {
        project_id: projectId,
        scope,
        title: "New conversation",
      });
      setConversationId(created.id);
      setMessages([]);
      setConversations((prev) => [created, ...prev]);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to start conversation",
      );
    }
  }

  async function submitQuestion(text: string) {
    if (!session?.access_token || !text.trim()) return;
    setAsking(true);
    setError(null);
    try {
      const result = await askCopilot(session.access_token, {
        message: text.trim(),
        conversation_id: conversationId,
        project_id: projectId,
        scope,
      });
      setConversationId(result.conversation.id);
      setMessages((prev) => {
        const withoutDup = prev.filter(
          (m) =>
            m.id !== result.user_message.id &&
            m.id !== result.assistant_message.id,
        );
        return [
          ...withoutDup,
          result.user_message,
          result.assistant_message,
        ];
      });
      setDraft("");
      setConversations((prev) => {
        const others = prev.filter((c) => c.id !== result.conversation.id);
        return [result.conversation, ...others];
      });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Copilot request failed",
      );
    } finally {
      setAsking(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void submitQuestion(draft);
  }

  if (loading) {
    return <LoadingState label="Opening AI PMO Copilot…" />;
  }

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 lg:flex-row">
      <aside className="border-border w-full shrink-0 space-y-4 border-b pb-4 lg:w-64 lg:border-b-0 lg:border-r lg:pr-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Conversations
          </h2>
          <Button type="button" size="sm" onClick={() => void onNewConversation()}>
            New
          </Button>
        </div>
        <ul className="space-y-1">
          {conversations.length === 0 ? (
            <li className="text-xs text-muted-foreground">No history yet</li>
          ) : (
            conversations.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  className={cn(
                    "w-full rounded-md px-2 py-1.5 text-left text-sm",
                    conversationId === c.id
                      ? "bg-primary text-primary-foreground"
                      : "text-foreground/80 hover:bg-muted",
                  )}
                  onClick={() => void openConversation(c.id)}
                >
                  {c.title || "Untitled"}
                </button>
              </li>
            ))
          )}
        </ul>
      </aside>

      <div className="min-w-0 flex-1 space-y-5">
        <PageHeader
          title="AI PMO Copilot"
          description="Helper for grounded questions across live database facts and project documents. Sources and missing information stay visible. Copilot never changes records without confirmation."
        />

        {error ? (
          <StatePanel
            tone="error"
            title="Copilot error"
            description={error}
          />
        ) : null}

        {!scopedProjectId ? (
          <div className="space-y-2">
            <Label htmlFor="copilot-project">Project scope</Label>
            <Select
              id="copilot-project"
              className="max-w-md"
              value={projectKey}
              onChange={(event) => {
                setProjectKey(event.target.value);
                setConversationId(null);
                setMessages([]);
              }}
            >
              <option value={ALL_PROJECTS}>All Projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </Select>
          </div>
        ) : (
          <p className="text-muted-foreground text-sm">
            Scoped to{" "}
            <span className="text-foreground font-medium">
              {outlet?.project?.name || scopedProjectId}
            </span>
          </p>
        )}

        {suggestions.length > 0 && messages.length === 0 ? (
          <div className="space-y-2">
            <p className="text-muted-foreground text-xs font-semibold tracking-wide uppercase">
              Suggested questions
            </p>
            <div className="flex flex-wrap gap-2">
              {suggestions.map((tip) => (
                <button
                  key={tip}
                  type="button"
                  className="border-border text-foreground hover:bg-muted rounded-md border px-3 py-1.5 text-left text-xs"
                  disabled={asking}
                  onClick={() => void submitQuestion(tip)}
                >
                  {tip}
                </button>
              ))}
            </div>
          </div>
        ) : null}

        <div className="space-y-4">
          {messages.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              Ask about health, open tasks, RAID, commercial status, or uploaded
              SOW/minutes content.
            </p>
          ) : (
            messages.map((message) => (
              <article
                key={message.id}
                className={cn(
                  "space-y-2 border-b border-border pb-4",
                  message.role === "user" ? "pl-0" : "pl-0",
                )}
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  {message.role === "user" ? "You" : "Copilot"}
                  {message.intent ? ` · ${message.intent}` : ""}
                </p>
                <div className="space-y-2 text-sm leading-relaxed text-foreground">
                  {message.content.split("\n").map((line, index) => {
                    const key = `${message.id}-line-${index}`;
                    if (!line.trim()) {
                      return <div key={key} className="h-2" />;
                    }
                    // Lightweight bold: **text**
                    const parts = line.split(/(\*\*[^*]+\*\*)/g);
                    return (
                      <p key={key} className="break-words">
                        {parts.map((part, partIndex) => {
                          if (
                            part.startsWith("**") &&
                            part.endsWith("**") &&
                            part.length > 4
                          ) {
                            return (
                              <strong key={`${key}-b-${partIndex}`}>
                                {part.slice(2, -2)}
                              </strong>
                            );
                          }
                          return (
                            <span key={`${key}-t-${partIndex}`}>{part}</span>
                          );
                        })}
                      </p>
                    );
                  })}
                </div>
                {message.sources?.length ? (
                  <ul className="space-y-1 text-xs text-muted-foreground">
                    {message.sources.map((source, index) => (
                      <li key={`${message.id}-src-${index}`}>
                        Source: {source.label}
                        {source.locator ? ` · ${source.locator}` : ""}
                        {source.kind === "structured" ? " · DB" : ""}
                      </li>
                    ))}
                  </ul>
                ) : null}
                {message.missing_information?.length ? (
                  <ul className="space-y-1 text-xs text-amber-800">
                    {message.missing_information.map((item) => (
                      <li key={item}>Missing: {item}</li>
                    ))}
                  </ul>
                ) : null}
                {message.proposed_actions?.length ? (
                  <ul className="space-y-1 text-xs text-foreground">
                    {message.proposed_actions.map((action) => (
                      <li key={action.summary}>
                        Proposed (confirmation required): {action.summary}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </article>
            ))
          )}
          {asking ? (
            <p className="text-sm text-muted-foreground">Thinking with project facts…</p>
          ) : null}
        </div>

        <form className="flex flex-col gap-3 sm:flex-row" onSubmit={onSubmit}>
          <Input
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="Ask a PMO question…"
            disabled={asking}
            required
          />
          <Button type="submit" disabled={asking || !draft.trim()}>
            {asking ? "Sending…" : "Ask"}
          </Button>
        </form>
      </div>
    </div>
  );
}
