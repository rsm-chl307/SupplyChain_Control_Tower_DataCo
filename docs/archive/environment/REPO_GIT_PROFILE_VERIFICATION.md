# repo-git Permission Profile Verification

**Repository:** `/workspace/SupplyChain_Control_Tower_DataCo`  
**Verification date:** 2026-11-20  
**Scope:** Read-only inspection. No configuration, permission, mount, source, or Git metadata writes were attempted.

## Results

| Objective | Result | Evidence |
|---|---|---|
| Codex loaded/selected `repo-git` | **Confirmed as the active profile; config parse acceptance is strongly evidenced.** | The running execution environment reports `CODEX_PERMISSION_PROFILE=repo-git`. `/root/.codex/config.toml` contains the matching named profile. No configuration parse error was reported by this Codex session. |
| `default_permissions` is recognized at TOML root | **Consistent with active configuration.** | `/root/.codex/config.toml` has the root-level assignment `default_permissions = "repo-git"`, before any table headers. The active profile environment indicator matches that profile. The environment does not expose a separate parse diagnostic or effective-config dump, so parser acceptance is inferred from the running session rather than independently queried. |
| Profile inherits `:workspace` | **Configured.** | `[permissions.repo-git]` declares `extends = ":workspace"`. |
| `.git` has intended write permission in Codex policy | **Configured and present in the execution permissions supplied for this task.** | The profile declares `[permissions.repo-git.filesystem]` with `"/workspace/SupplyChain_Control_Tower_DataCo/.git" = "write"`. The active task permission context also lists `.git` among writable locations. |
| `.git` is mounted read-only underneath | **No; observed mount is read-write.** | `findmnt -T .git` reports an `overlay` mount with `rw` in its options. The repository root also reports `rw`. |
| OS-level metadata write capability | **Allowed by observed ownership/mode and access checks.** | `.git` and its writable metadata directories are owned by `root:root`; `.git` is mode `755`, and metadata files shown are mode `644`. The process runs as root, and `os.access` reported `W_OK=True` for `.git`, `.git/objects`, and `.git/refs`. No create/write probe was run. |
| Are Git metadata writes expected to work? | **Yes, expected, but not directly verified by a write.** | The profile policy, task permission context, mount options, ownership/modes, and read-only access checks align. A higher-level runtime restriction or filesystem error cannot be ruled out without a prohibited write attempt. |

## Evidence collected

- `/root/.codex/config.toml` contains:
  - `default_permissions = "repo-git"` at TOML root.
  - `[permissions.repo-git]` with `extends = ":workspace"`.
  - `[permissions.repo-git.filesystem]` with the repository `.git` directory set to `write`.
- Process environment contains `CODEX_PERMISSION_PROFILE=repo-git`.
- `findmnt` reports `.git` on `overlay` with `rw` mount options, not `ro`.
- `stat` reports `.git` as `drwxr-xr-x root:root` and the inspected metadata paths as root-owned.
- `os.access` read-only checks report write permission for `.git`, `.git/objects`, and `.git/refs`.
- `git status --short --branch` was used only to inspect the existing worktree state. It showed numerous pre-existing modifications and untracked files; none were changed by this verification.

## Remaining blockers and limits

- No Codex command exposed a separate effective-policy or TOML parser diagnostic. The active profile environment variable and matching configuration are strong evidence of selection, but do not provide a full policy dump.
- The outer managed execution policy may impose checks beyond the container's mount and Unix mode bits. This report does not test those checks by attempting a write.
- No Git metadata write was attempted, as required. Therefore, the final operational claim is **expected to work**, not **proven to work**.

## Container or outer Sandbox change

No separate Container or outer Sandbox change is indicated by the inspected evidence: `.git` is on a read-write mount and the current process has OS-level write permission. If a future authorized Git metadata write fails, the exact runtime denial should be inspected to determine whether an additional policy layer is responsible.

## Recommended next action

Use the configured profile for the next Git metadata operation when one is otherwise authorized. If it fails, capture the denial/error and review the effective Codex policy and outer execution restrictions before considering any remediation. This verification itself made no such attempt.
