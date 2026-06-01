# Team Communication Hub

> This file is the single source of truth for all task assignments, progress updates, and completion reports.
> All team members — Manager, Developer 1, and Developer 2 — read and write here.

---

## Team Roster

| Role | Name | Branch | Responsibility |
|------|------|--------|----------------|
| Manager | Claude (Head Manager) | `main` | Planning, task assignment, merge approval, reporting to client |
| Developer 1 | Dev-1 | `dev-1` | Assigned tasks by Manager, commits to `dev-1`, reports here |
| Developer 2 | Dev-2 | `dev-2` | Assigned tasks by Manager, commits to `dev-2`, reports here |

---

## Communication Protocol

- **Manager → Developer**: Post a new task block under `## Task Log` with status `[ASSIGNED]`
- **Developer → Manager**: Update the task block with progress notes and change status to `[IN PROGRESS]` or `[DONE]`
- **Manager Review**: Manager marks tasks `[VERIFIED]` or `[REVISION NEEDED]` after checking work
- **All timestamps**: Use format `YYYY-MM-DD HH:MM`

---

## Git Branching Workflow

```
main  ──────────────────────────────────► (always stable, Manager-controlled)
  │
  ├──► dev-1  (Developer 1 works here, commits all changes to this branch)
  │
  └──► dev-2  (Developer 2 works here, commits all changes to this branch)
```

**Rules:**
1. Developers **never commit directly to `main`**
2. Each developer works exclusively on their own branch (`dev-1` or `dev-2`)
3. When a task is complete, the developer commits all changes with a clear message and reports `[DONE]` here
4. **Manager reviews** the branch, then approves the merge into `main`
5. After merge is approved and done, Manager posts `[MERGED → main]` in the task block
6. Developers pull the latest `main` before starting the next task to stay in sync

**Commit message format developers must follow:**
```
[Dev-1] short description of what was done

- bullet point of change 1
- bullet point of change 2
```

---

## Status Legend

| Tag | Meaning |
|-----|---------|
| `[ASSIGNED]` | Task given to developer, not yet started |
| `[IN PROGRESS]` | Developer is actively working |
| `[DONE]` | Developer finished, committed to their branch, reported back |
| `[VERIFIED]` | Manager confirmed work is correct, ready to merge |
| `[MERGED → main]` | Manager merged the branch into main |
| `[REVISION NEEDED]` | Manager found issues, developer must fix and re-commit |
| `[BLOCKED]` | Developer cannot proceed — needs input |

---

## Task Log

> Tasks will appear below as they are assigned. Most recent task at the top.

<!-- TASKS START HERE -->

---

## Notes & Decisions

> Shared context, architectural decisions, or clarifications that affect the whole team.

<!-- NOTES START HERE -->
