# UI Design Brief — My PMO Workspace

## Product feel

My PMO Workspace is a **practical project management tool** for one PMO professional. The interface should feel like day-to-day delivery work: projects, tasks, RAID, commercial records, documents, and reports — not a generic chatbot product and not an analytics-only dashboard.

Primary jobs in the UI:

1. See portfolio health and open work at a glance.
2. Maintain structured records (tasks, RAID, process, POs/invoices).
3. Upload and approve document-derived candidates.
4. Search project knowledge (RAG) with clear index status.
5. Ask Copilot grounded questions with sources — as a helper, not the home screen.
6. Generate editable status reports and download PDFs.

---

## Design direction

| Attribute | Choice |
| --- | --- |
| Theme | Clean **light** theme only for MVP |
| Background | White / light neutral (`#F7F9FC` → white cards) |
| Accents | **Navy** primary + restrained blue highlights |
| Typography | IBM Plex Sans — readable, operational, non-decorative |
| Density | Compact tables and forms; useful whitespace between sections |
| Radius | Modest (`~8–10px`); avoid large soft “marketing” cards |
| Motion | Minimal — loading spinners and sidebar drawer only |
| Icons | Lucide, small, functional |

### Colour tokens (intent)

- **Primary (navy):** actions, active nav, focus rings  
- **Secondary / muted:** filters, inactive chips, table headers  
- **RAG / health:** Green = indexed/healthy; Amber = in progress / caution; Red = failed / critical; Slate = not started / not assessed  
- **Destructive:** delete / hard errors only  
- Avoid purple gradients, dark-mode chrome, glow effects, and emoji as UI.

### Layout

- **Sidebar** (desktop persistent, mobile drawer): primary module navigation.
- **Top bar:** product context, current section title, signed-in user, sign out.
- **Content:** max width ~72rem for list/detail pages; Copilot may use a split layout.
- **Project workspace:** sticky horizontal sub-nav for module tabs (scroll on mobile).

### Components

| Pattern | Rules |
| --- | --- |
| Buttons | Primary = commit; Outline = secondary; Ghost = low emphasis. Disabled when action unavailable. Never show a control that does nothing. |
| Forms | Label above control; consistent `h-10` inputs/selects; grid alignment on `md+`. |
| Tables | Compact row height; sticky header optional; **horizontal scroll** on small screens; wrap long text; no clipped action buttons. |
| Badges | Status, health (RAG traffic light), indexing status — colour + text label. |
| Empty / loading / error | Shared `StatePanel` / `LoadingState`; empty states offer a real next action when available. |
| Copilot | Secondary surface: history rail + transcript + ask box. Sources and missing-info lists always visible when present. |

---

## Screen inventory and expectations

| Screen | Role | Must show |
| --- | --- | --- |
| Login | Auth only | Clear brand, sign-in/up, config error if Supabase missing |
| Dashboard | Portfolio pulse | Live metrics, health/status, project table — no fake charts |
| Projects | CRUD list | Filters, health badges, archive/restore that work |
| Project workspace | Context shell | Name, status, health, module tabs |
| Tasks & RAID | Execution | Filters, CRUD forms, overdue/critical badges |
| Process Excellence | Quality | Typed records, compact table |
| PO & Invoices | Commercial | Currency-separated summary; pending reason labels |
| Data Upload | Ingestion | Upload/list/retry; processing status honest |
| Extraction review | Approval | Approve/reject only; no silent writes |
| Knowledge Hub | RAG | Index status badges; citations; empty/no-hit messaging |
| Copilot | Q&A helper | Scope, sources, missing info, no silent mutations |
| Reports & MIS | MIS pack | Type/period/project; editable commentary; history + download |
| Settings | Prefs | Display name, timezone, currency, date format |

---

## Review checklist (Prompt 20)

| Issue | Finding | Remediation |
| --- | --- | --- |
| Overflowing cards | Dense dashboard panels + StatePanel padding competed for space | Tighter panel padding; metric cards stay single-purpose |
| Broken / clipped tables | Several tables used `overflow-hidden` without `overflow-x-auto` | Shared `DataTable` shell with horizontal scroll |
| Inconsistent spacing / headers | Mix of `h1`/`h2`, undefined `font-display`, hard-coded slate | Shared `PageHeader`; IBM Plex via theme; semantic tokens |
| Misaligned forms | Native selects vs Input height drift | Shared `Select` / `Textarea` matching Input |
| Text clipping | Long filenames / titles in narrow columns | `min-w-0`, truncate or wrap in table cells |
| Unusable mobile | Sidebar + wide tables | Drawer nav retained; tables scroll; workspace tabs scroll |
| Buttons that don’t act | Empty-state used full page reloads; stubs claimed “Phase 1” | `useNavigate`; remove dead stubs from live routes |
| Placeholder as complete | Login/dashboard copy still said Phase 1 / “later modules” | Copy updated to current capability |
| RAG status unclear | Indexing as plain coloured text | Dedicated indexing status badges |

---

## Do / don’t

**Do**

- Prefer live DB figures and honest “Not recorded” / empty states.
- Keep Copilot visually secondary to structured modules.
- Show indexing and health with the same badge language across Hub and projects.
- Keep tables scannable: fewer decorative borders, clearer column hierarchy.

**Don’t**

- Present stub routes as finished modules.
- Invent metrics or blend currencies in summary chips.
- Turn the home experience into a chat-first product.
- Use dark theme, purple marketing gradients, or oversized hero cards inside the app shell.

---

## Implementation notes

Shared frontend building blocks (Phase 10+ polish):

- `components/layout/PageHeader.tsx`
- `components/ui/select.tsx`, `textarea.tsx`
- `components/ui/data-table.tsx`
- `components/status/StatusBadge.tsx` (health, status, indexing)
- Enhanced `StatePanel` / `LoadingState`

Workflow behaviour (CRUD, approve, generate report, Copilot ask) must remain unchanged by visual polish.
