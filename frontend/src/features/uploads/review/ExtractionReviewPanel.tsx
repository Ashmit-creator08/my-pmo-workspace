import { useState } from "react";

import { StatePanel } from "@/components/states/StatePanel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  approveCandidate,
  rejectCandidate,
  updateCandidate,
  type CandidateEntityType,
  type ExtractionCandidate,
} from "@/lib/documents";

const ENTITY_OPTIONS: CandidateEntityType[] = [
  "task",
  "action_item",
  "risk",
  "issue",
  "milestone",
  "decision",
  "project_update",
  "process_observation",
  "commercial",
  "invoice",
  "note",
];

export function ExtractionReviewPanel({
  token,
  candidates,
  onChanged,
  onError,
}: {
  token: string;
  candidates: ExtractionCandidate[];
  onChanged: () => Promise<void> | void;
  onError: (message: string) => void;
}) {
  const [titles, setTitles] = useState<Record<string, string>>(() =>
    Object.fromEntries(candidates.map((item) => [item.id, item.title])),
  );
  const [types, setTypes] = useState<Record<string, CandidateEntityType>>(() =>
    Object.fromEntries(
      candidates.map((item) => [item.id, item.entity_type]),
    ),
  );
  const [busyId, setBusyId] = useState<string | null>(null);

  async function run(
    candidateId: string,
    action: () => Promise<unknown>,
  ) {
    setBusyId(candidateId);
    try {
      await action();
      await onChanged();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Review action failed");
    } finally {
      setBusyId(null);
    }
  }

  if (candidates.length === 0) {
    return (
      <StatePanel
        title="No pending candidates"
        description="Upload a document or paste a manual update that contains extractable text. Unsupported extraction cases appear on the history tab."
      />
    );
  }

  return (
    <div className="space-y-4">
      <StatePanel
        title="Structured extraction review"
        description="Edit, approve, reject, or link to an existing record. Nothing is written to tasks, RAID, milestones, process, or commercial tables until you approve. Source document and locator are stored on approval."
      />
      {candidates.map((candidate) => {
        const title = titles[candidate.id] ?? candidate.title;
        const entityType = types[candidate.id] ?? candidate.entity_type;
        const busy = busyId === candidate.id;
        return (
          <div
            key={candidate.id}
            className="border-border bg-card space-y-3 rounded-xl border p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-muted-foreground text-xs uppercase tracking-wide">
                  {entityType}
                  {candidate.confidence ? ` · ${candidate.confidence}` : ""}
                </p>
                <p className="text-sm">
                  Source locator: {candidate.source_locator || "—"}
                </p>
                {candidate.possible_duplicate_id ? (
                  <p className="text-amber-700 dark:text-amber-400 mt-1 text-xs">
                    Possible duplicate in {candidate.possible_duplicate_table}:{" "}
                    {candidate.possible_duplicate_id.slice(0, 8)}… Use Link
                    existing or Force create.
                  </p>
                ) : null}
              </div>
              <p className="text-muted-foreground text-xs">
                Doc {candidate.document_id.slice(0, 8)}
              </p>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-2 md:col-span-2">
                <Label htmlFor={`cand-title-${candidate.id}`}>Title</Label>
                <Input
                  id={`cand-title-${candidate.id}`}
                  value={title}
                  onChange={(event) =>
                    setTitles((current) => ({
                      ...current,
                      [candidate.id]: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor={`cand-type-${candidate.id}`}>Entity type</Label>
                <select
                  id={`cand-type-${candidate.id}`}
                  className="border-input bg-background h-10 w-full rounded-md border px-3 text-sm"
                  value={entityType}
                  onChange={(event) =>
                    setTypes((current) => ({
                      ...current,
                      [candidate.id]: event.target
                        .value as CandidateEntityType,
                    }))
                  }
                >
                  {ENTITY_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label>Payload preview</Label>
                <pre className="bg-muted/40 max-h-24 overflow-auto rounded-md p-2 text-xs">
                  {JSON.stringify(candidate.payload ?? {}, null, 2)}
                </pre>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() =>
                  void run(candidate.id, () =>
                    updateCandidate(token, candidate.id, {
                      title,
                      entity_type: entityType,
                      payload: { ...candidate.payload, title },
                    }),
                  )
                }
              >
                Save edits
              </Button>
              <Button
                type="button"
                size="sm"
                disabled={busy}
                onClick={() =>
                  void run(candidate.id, () =>
                    approveCandidate(token, candidate.id, {
                      edits: {
                        title,
                        entity_type: entityType,
                        payload: { ...candidate.payload, title },
                      },
                    }),
                  )
                }
              >
                Approve (create)
              </Button>
              {candidate.possible_duplicate_id &&
              candidate.possible_duplicate_table ? (
                <>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    disabled={busy}
                    onClick={() =>
                      void run(candidate.id, () =>
                        approveCandidate(token, candidate.id, {
                          edits: {
                            title,
                            entity_type: entityType,
                            payload: { ...candidate.payload, title },
                          },
                          link_existing_id: candidate.possible_duplicate_id!,
                          link_existing_table:
                            candidate.possible_duplicate_table!,
                        }),
                      )
                    }
                  >
                    Link existing
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={busy}
                    onClick={() =>
                      void run(candidate.id, () =>
                        approveCandidate(token, candidate.id, {
                          edits: {
                            title,
                            entity_type: entityType,
                            payload: { ...candidate.payload, title },
                          },
                          force_create: true,
                        }),
                      )
                    }
                  >
                    Force create
                  </Button>
                </>
              ) : null}
              <Button
                type="button"
                size="sm"
                variant="ghost"
                disabled={busy}
                onClick={() =>
                  void run(candidate.id, () =>
                    rejectCandidate(token, candidate.id, "Rejected in review"),
                  )
                }
              >
                Reject
              </Button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
