# Codex CLI / VS Code environment inheritance repair

Date: 2026-11-26. Status: **environment inheritance verified; VS Code credential service returns code 127; no push attempted in this diagnosis**.

## Credential failure boundary diagnosis — 2026-11-26 13:10 UTC

Current CLI version: `codex-cli 0.170.0`. The active user config at `/root/.codex/config.toml` is readable, has `shell_environment_policy.inherit = "all"`, and includes both VS Code variable names in `include_only`. The config file predates this Codex process; `CODEX_HOME` is not overridden, no project or system config file was found, and the running CLI has no `shell_environment_policy` command-line override. The effective command environment contains both variables. These observations establish that the relevant policy is effective in this session; there is no observed Codex filtering of either variable. Official OpenAI documentation describes `include_only` as a supported legacy allowlist and confirms that it cannot restore an absent parent value: [advanced configuration](https://learn.chatgpt.com/docs/config-file/config-advanced).

| Process or boundary | `REMOTE_CONTAINERS_IPC` | `VSCODE_IPC_HOOK_CLI` | Observation |
| --- | --- | --- | --- |
| Previously successful VS Code integrated terminal | SET | SET | Historical report from the earlier terminal session; not remeasured now. |
| Visible immediate parent of active Codex process (`sleep` supervisor) | UNSET | UNSET | Escalated `/proc` process-chain check. This is a reparented supervisor, not proof of the original launch terminal's environment. |
| Active `codex` CLI process | SET | SET | Direct `/proc` environment check, in sandbox and escalated process views. |
| Codex command shell (`bash`) | SET | SET | Direct `/proc` environment check. |
| Command execution process (`python`) | SET | SET | Direct `/proc` environment check. |
| Git helper launch | SET | SET | The direct helper test received the command process environment; the helper's short-lived environment was not independently sampled. |

Both variable values refer to existing Unix sockets owned by the command process user, with mode `0755`. The configured Git helper's Node executable and script exist and are readable; the executable is executable. Direct socket connects from the normal sandbox process return `PermissionError`, which identifies a sandbox restriction. Direct connects from escalated execution succeed for **both** sockets. No socket path or variable value was printed.

Git's configured VS Code Dev Containers helper is invoked by `git credential fill`. In escalated execution, Git returns 128, with neither username nor password supplied. Directly invoking the configured helper with `get` twice in escalated execution produced exit code **127** each time, zero stdout bytes, and zero stderr bytes. The inspected helper script forwards the request over the `REMOTE_CONTAINERS_IPC` socket and exits with the `code` returned in the service's JSON response. Its local IPC connection-error branch exits **1** and emits an error. The repeated silent **127**, combined with a successful direct socket connect, places the observed failure at the **VS Code Dev Containers credential service response / its upstream Git credential operation**, after Codex inheritance, helper launch, and IPC connection. The exact reason that service returns 127 is not visible in this process; the evidence does not establish whether its upstream helper is unavailable or the service has another internal failure.

| Possible failure | Current finding |
| --- | --- |
| Missing variables or Codex filtering | Ruled out in the active Codex and command processes. |
| Missing, invalid, or inaccessible IPC endpoint | Sockets exist; escalated direct connects succeed. Sandbox access is denied separately. |
| Local helper executable failure | Node and script are present; the helper runs and returns the service-provided code 127. |
| VS Code authentication service / upstream helper failure | **Observed failing boundary:** service supplies no credential and returns code 127. Internal cause remains unobserved. |
| GitHub HTTPS authentication rejection | Not observed. `git credential fill` fails before any GitHub request. The earlier dry run failed because Git had no username. |

The previously successful VS Code terminal dry run proves that authentication worked in that earlier terminal context, but it was for an earlier checkpoint and is not a current same-session comparison. The original launch terminal is not visible as a live ancestor of this Codex process. The immediate `sleep` supervisor having both variables unset does not negate their verified presence in the active Codex process.

**Recommended root-cause fix:** Restore the VS Code Dev Containers Git credential service in the active VS Code session, then verify that `git credential fill` succeeds in the VS Code integrated terminal before relaunching Codex. This targets the boundary returning code 127; another Codex allowlist change cannot resolve the observed service response. No configuration, Git settings, credentials, sockets, packages, project work, or Git history were changed, and no Git push was run during this diagnosis.

## New Codex session verification — 2026-11-26 12:59 UTC

The restarted Codex command execution environment reports `REMOTE_CONTAINERS_IPC=SET` and `VSCODE_IPC_HOOK_CLI=SET`. Their values were not printed. The visible command-runner parent process chain also has both variables set. This confirms that the `include_only` repair is effective in this session.

Git's configured VS Code Dev Containers credential helper did not supply GitHub credentials: `git credential fill` returned 128 both in the sandbox and in escalated execution. The IPC path exists and is a socket, but a direct sandbox connection was denied; escalated credential lookup still failed. The escalated `git push --dry-run origin main` returned 128 with `could not read Username for 'https://github.com': No such device or address`. The sandbox dry run separately could not resolve `github.com` because of sandbox network restrictions. No credential value or IPC path was printed or hardcoded.

The required dry-run gate failed. No `git fetch`, actual push, post-push fetch, or GitHub remote-SHA verification was performed in this continuation. The locally stored `origin/main` is still `7de1ea97609e6fe908a0a08ecab45db89f3f15df`; this is **not** a fresh remote observation. Local `HEAD` remains `445bc3e8679c052ac70eea390c0082de6a98d10a`. Read-only inspection shows the cached `origin/main` is an ancestor of `HEAD`, `git log origin/main..HEAD --oneline` contains only `445bc3e`, and that commit contains exactly the ten approved Cloud Foundation documents. A live fetch and ancestry check remain required before any eventual push.

The remaining blocker is GitHub HTTPS credential availability through the configured VS Code helper in this execution context. No application code, Git history, P5 lock, real API endpoint, or Cloud deployment was changed.

## Prior-session root cause and execution chain

The Owner's VS Code integrated terminal has `REMOTE_CONTAINERS_IPC` and `VSCODE_IPC_HOOK_CLI`. The existing VS Code Dev Containers Git credential helper uses `REMOTE_CONTAINERS_IPC` to reach its extension socket. The helper, Node.js binary and matching socket exist in this container. Codex CLI 0.170.0 runs commands through a sandboxed command runner; the command shell and its PID 1 process lack both variables. A manually supplied matching socket path let an escalated process connect but did not yield GitHub authentication, so a fixed socket path is not a safe permanent solution.

The local `/root/.codex/config.toml` had `[shell_environment_policy] inherit = "all"` plus an `include_only` list that omitted both VS Code variables. The documented Codex configuration says an include list is an allowlist and cannot restore excluded values. This is a confirmed local configuration defect at the Codex command-environment filter. Whether the parent Codex CLI process itself received the variables remains unverified from this command runner; a fresh CLI launch is required to test the full chain. No evidence establishes a VS Code or Dev Containers upstream defect. [Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference).

## Change and backup

Backed up the existing user configuration to `/tmp/codex-config-before-vscode-ipc-20261126T120356Z.toml`. Added only `REMOTE_CONTAINERS_IPC` and `VSCODE_IPC_HOOK_CLI` to `shell_environment_policy.include_only`. No socket path, credential or token was added. No Git, VS Code workspace, Dev Container or application setting was changed. A current-session read confirms each key appears once in the policy.

This allows the currently valid values supplied by the active VS Code connection to pass into future Codex command shells. It requires relaunching Codex CLI from the VS Code integrated terminal. This session's already-running command runner still reports both variables unset and cannot verify the after-state.

## Prior-session verification checkpoint

| Check | Result |
| --- | --- |
| Node.js executable and helper script | Present; previously verified executable/readable |
| Matching Dev Containers socket | Reachable in escalated execution, but helper authentication remained unavailable |
| Current command shell before/after config edit | Both VS Code variables UNSET; restart required |
| GitHub dry-run after fresh Codex CLI launch | NOT RUN |
| Commit `445bc3e` pushed | NO; local HEAD `445bc3e8679c052ac70eea390c0082de6a98d10a`, remote last verified `7de1ea97609e6fe908a0a08ecab45db89f3f15df` |

## Required continuation

Relaunch Codex CLI from the same VS Code integrated terminal. In the new session, report only SET/UNSET for `REMOTE_CONTAINERS_IPC` and `VSCODE_IPC_HOOK_CLI`, confirm the helper can authenticate via `git push --dry-run origin main`, then fetch and verify ancestry and the exact ten-file `445bc3e` commit before the authorized push. Fetch again and compare the live remote SHA. If the variables are still missing, inspect the new Codex parent environment without printing values; do not hardcode socket paths or copy credentials.

No project source, tests, P5 lock, Git history or remote URL was changed. No real API call or deployment occurred.
