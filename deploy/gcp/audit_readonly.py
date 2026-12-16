#!/usr/bin/env python3
"""Read-only audit of the W4 GCP setup (docs/web_app/GCP_SETUP_PROMPTS_zh-TW.md).

Run by the Owner in Cloud Shell (already signed in; nothing is installed or stored):

    python3 audit_readonly.py control-tower-web-yj12mklj9                 # before deploying (all gates)
    python3 audit_readonly.py control-tower-web-yj12mklj9 --post-deploy   # after the first deploy

Safety:
- Only list / describe / get-iam-policy commands run (see ALLOWED). Anything else is refused before it runs.
- Secret values are never read: no `secrets versions access`. Only version metadata (state) is listed.
- No keys are created, no IAM policy is changed, no API is enabled, nothing is deployed.
- Prompts are disabled, so gcloud cannot offer to enable an API.
- User accounts in IAM policies are masked (user:***) so the output can be pasted back safely.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

REGION = "asia-east1"
APIS = {"run.googleapis.com": "Cloud Run Admin API", "artifactregistry.googleapis.com": "Artifact Registry API",
        "cloudbuild.googleapis.com": "Cloud Build API", "secretmanager.googleapis.com": "Secret Manager API",
        "iam.googleapis.com": "IAM API"}
# web-session-secret: signs session cookies; the image refuses to start without it (api/settings.py, W4 2026-12-16).
SECRETS = ("web-openai-api-key", "web-ai-access-salt-hex", "web-ai-access-scrypt-hex", "web-session-secret")
DEPLOYER_ROLES = {"roles/run.admin", "roles/artifactregistry.writer", "roles/logging.logWriter"}
BROAD_ROLES = {"roles/owner", "roles/editor", "roles/iam.serviceAccountUser", "roles/iam.serviceAccountTokenCreator",
               "roles/iam.serviceAccountKeyAdmin", "roles/resourcemanager.projectIamAdmin"}
ACCESSOR = "roles/secretmanager.secretAccessor"
# Read-only command prefixes; anything else is refused.
ALLOWED = (("services", "list"), ("iam", "service-accounts", "list"), ("iam", "service-accounts", "keys", "list"),
           ("iam", "service-accounts", "get-iam-policy"), ("projects", "get-iam-policy"), ("projects", "describe"),
           ("secrets", "list"), ("secrets", "describe"), ("secrets", "versions", "list"),
           ("secrets", "get-iam-policy"), ("artifacts", "repositories", "list"), ("artifacts", "repositories", "describe"), ("run", "services", "list"),
           ("billing", "projects", "describe"), ("builds", "triggers", "list"), ("builds", "connections", "list"),
           ("run", "services", "describe"), ("run", "services", "get-iam-policy"), ("logging", "read"))
SERVICE = "control-tower-api"
CONFIG = "api/cloudbuild.yaml"

results: list[tuple[str, str, str]] = []


def record(status: str, area: str, text: str) -> None:
    results.append((status, area, text))


def gcloud(*args: str):
    """Run one read-only gcloud command and return parsed JSON (None on error, with the reason recorded)."""
    if not any(args[:len(prefix)] == prefix for prefix in ALLOWED) or "access" in args:
        raise SystemExit(f"Refused a command that is not read-only: {args}")
    env = dict(os.environ, CLOUDSDK_CORE_DISABLE_PROMPTS="1")
    done = subprocess.run(["gcloud", *args, "--format=json"], capture_output=True, text=True, env=env)
    if done.returncode != 0:
        reason = (done.stderr.strip().splitlines() or ["unknown error"])[-1][:300]
        record("WARNING", "gcloud", f"Could not run `gcloud {' '.join(args[:4])}`: {reason}")
        return None
    return json.loads(done.stdout or "null")


def mask(member: str) -> str:
    return "user:***" if member.startswith("user:") else member


def audit(project: str) -> None:
    p = ("--project", project)
    runtime = f"serviceAccount:web-api-runtime@{project}.iam.gserviceaccount.com"
    deployer = f"serviceAccount:web-api-deployer@{project}.iam.gserviceaccount.com"

    # 1. APIs
    enabled = gcloud("services", "list", "--enabled", *p)
    if enabled is not None:
        names = {item["config"]["name"] for item in enabled}
        for api, label in APIS.items():
            record("PASS" if api in names else "FAIL", "API", f"{label} ({api}) {'enabled' if api in names else 'NOT enabled'}")

    # 2. Service accounts and user-managed keys
    accounts = gcloud("iam", "service-accounts", "list", *p)
    emails = {}
    if accounts is not None:
        emails = {a["email"]: a for a in accounts}
        for member in (runtime, deployer):
            email = member.split(":", 1)[1]
            account = emails.get(email)
            if not account:
                record("FAIL", "Service account", f"{email} missing")
                continue
            record("WARNING" if account.get("disabled") else "PASS", "Service account",
                   f"{email} exists{' but is DISABLED' if account.get('disabled') else ''}")
            keys = gcloud("iam", "service-accounts", "keys", "list", "--iam-account", email, "--managed-by", "user", *p)
            if keys is not None:
                record("PASS" if not keys else "WARNING", "Service account",
                       f"{email}: {len(keys)} user-managed key(s){' (expected 0; delete them)' if keys else ''}")

    # 3. Project-level IAM
    policy = gcloud("projects", "get-iam-policy", project)
    if policy is not None:
        roles_of: dict[str, set[str]] = {}
        for binding in policy.get("bindings", []):
            for member in binding.get("members", []):
                roles_of.setdefault(member, set()).add(binding["role"] + (" (conditional)" if binding.get("condition") else ""))
        runtime_roles = roles_of.get(runtime, set())
        record("PASS" if not runtime_roles else "FAIL", "IAM runtime",
               "web-api-runtime has no project-level role" if not runtime_roles
               else f"web-api-runtime has project-level roles {sorted(runtime_roles)} (expected none)")
        deployer_roles = {r.split(" ")[0] for r in roles_of.get(deployer, set())}
        for role in sorted(DEPLOYER_ROLES):
            record("PASS" if role in deployer_roles else "FAIL", "IAM deployer",
                   f"web-api-deployer {'has' if role in deployer_roles else 'is MISSING'} {role}")
        extra = deployer_roles - DEPLOYER_ROLES
        for role in sorted(extra):
            bad = role in BROAD_ROLES or role.startswith("roles/secretmanager.")
            record("FAIL" if bad else "WARNING", "IAM deployer", f"web-api-deployer has an extra project role {role}")
        for member, roles in sorted(roles_of.items()):
            if member.startswith("serviceAccount:") and member not in (runtime, deployer) and \
                    any(r.split(" ")[0] in (ACCESSOR, "roles/secretmanager.admin") for r in roles):
                note = " (expected: the Cloud Build service agent stores the GitHub connection token)" \
                    if "gcp-sa-cloudbuild" in member else ""
                record("WARNING", "IAM project", f"{member} can read every secret in the project ({sorted(roles)}){note}")

    # 4. Deployer may act as runtime (Service Account User on the runtime account only)
    if f"web-api-runtime@{project}.iam.gserviceaccount.com" in emails:
        sa_policy = gcloud("iam", "service-accounts", "get-iam-policy", runtime.split(":", 1)[1], *p)
        if sa_policy is not None:
            users = {m for b in sa_policy.get("bindings", []) if b["role"] == "roles/iam.serviceAccountUser"
                     for m in b.get("members", [])}
            record("PASS" if deployer in users else "FAIL", "IAM deployer→runtime",
                   f"web-api-deployer {'has' if deployer in users else 'is MISSING'} Service Account User on web-api-runtime")
            for member in sorted(users - {deployer}):
                record("WARNING", "IAM deployer→runtime", f"{mask(member)} can also act as web-api-runtime")

    # 5. Secrets: existence, version states (metadata only), who can read them
    listed = gcloud("secrets", "list", *p)
    if listed is not None:
        names = {s["name"].rsplit("/", 1)[-1] for s in listed}
        for other in sorted(names - set(SECRETS)):
            access = gcloud("secrets", "get-iam-policy", other, *p)
            if access is None:
                continue
            readers = {m for b in access.get("bindings", []) if b["role"].startswith("roles/secretmanager.")
                       for m in b.get("members", [])}
            for member, label in ((runtime, "web-api-runtime"), (deployer, "web-api-deployer")):
                if member in readers:
                    record("FAIL", "IAM secret", f"{label} has a Secret Manager role on {other} (outside the 4 app secrets)")
            record("INFO", "Secret", f"other secret {other} (not used by the app; neither app account can read it)")
        for secret in SECRETS:
            if secret not in names:
                record("FAIL", "Secret", f"{secret} missing")
                continue
            versions = gcloud("secrets", "versions", "list", secret, *p) or []
            states = [v.get("state") for v in versions]
            enabled_count = states.count("ENABLED")
            active = [s for s in states if s in ("ENABLED", "DISABLED")]
            if enabled_count == 1 and len(active) == 1:
                status = "PASS"
            elif enabled_count == 0:
                status = "FAIL"
            else:
                status = "WARNING"
            record(status, "Secret", f"{secret}: {enabled_count} ENABLED version(s); all states {states}"
                   + (" — destroy unused versions (DISABLED still counts toward the free 6)" if len(active) > 1 else ""))
            meta = gcloud("secrets", "describe", secret, *p) or {}
            if meta.get("rotation") or meta.get("topics"):
                record("WARNING", "Secret", f"{secret}: rotation or Pub/Sub topics set (not needed)")
            access = gcloud("secrets", "get-iam-policy", secret, *p)
            if access is not None:
                readers = {m for b in access.get("bindings", []) if b["role"] in (ACCESSOR, "roles/secretmanager.admin")
                           for m in b.get("members", [])}
                record("PASS" if runtime in readers else "FAIL", "IAM secret",
                       f"{secret}: web-api-runtime {'has' if runtime in readers else 'is MISSING'} Secret Accessor")
                if deployer in readers:
                    record("FAIL", "IAM secret", f"{secret}: web-api-deployer can read it (it must not)")
                for member in sorted(readers - {runtime, deployer}):
                    record("WARNING", "IAM secret", f"{secret}: {mask(member)} can also read it")

    # 6. Phase 1 prerequisites: the image repository and billing.
    repos = gcloud("artifacts", "repositories", "list", "--location", REGION, *p)
    if repos is not None:
        repo = next((r for r in repos if r["name"].endswith("/control-tower")), None)
        if not repo:
            record("FAIL", "Artifact Registry", f"control-tower missing in {REGION} (prompt 6)")
        else:
            record("PASS" if repo.get("format") == "DOCKER" else "FAIL", "Artifact Registry",
                   f"control-tower exists, format {repo.get('format')}")
            # The list call omits cleanup policies; describe returns them.
            repo = gcloud("artifacts", "repositories", "describe", "control-tower", "--location", REGION, *p) or repo
            policies = list((repo.get("cleanupPolicies") or {}).values())
            keeps = [c.get("mostRecentVersions", {}).get("keepCount") for c in policies if c.get("action") == "KEEP"]
            deletes = [c for c in policies if c.get("action") == "DELETE"]
            text = (f"cleanup: keep most recent {keeps or 'none'}, {len(deletes)} delete rule(s), "
                    f"dry run {bool(repo.get('cleanupPolicyDryRun'))}")
            works = bool(keeps) and bool(deletes) and not repo.get("cleanupPolicyDryRun")
            record("PASS" if works else "WARNING", "Artifact Registry", text + ("" if works else
                   " — old images are only removed with a KEEP rule plus a DELETE rule and dry run off"))
    billing = gcloud("billing", "projects", "describe", project)
    if billing is not None:
        record("PASS" if billing.get("billingEnabled") else "FAIL", "Billing",
               "billing enabled" if billing.get("billingEnabled") else "billing NOT enabled")

    # 7. Gate: which Cloud Build triggers could deploy on a push (2nd gen triggers are regional).
    triggers = []
    for scope in (("--region", REGION), ()):
        found = gcloud("builds", "triggers", "list", *scope, *p)
        triggers += found or []
    if not triggers:
        record("PASS", "Cloud Build trigger", "no trigger exists, so a push cannot start a build")
    deploying = []
    for t in triggers:
        event = t.get("repositoryEventConfig") or t.get("github") or {}
        branch = (event.get("push") or {}).get("branch")
        repo = event.get("repository", "").rsplit("/", 1)[-1] or event.get("name", "")
        account = (t.get("serviceAccount") or "").rsplit("/", 1)[-1]
        approval = bool((t.get("approvalConfig") or {}).get("approvalRequired"))
        summary = (f"{t.get('name')}: {'DISABLED, ' if t.get('disabled') else ''}push branch {branch!r}, repo {repo!r}, "
                   f"approval required {approval}, "
                   f"config {t.get('filename')!r}, service account {account or 'default'!r}, "
                   f"included files {t.get('includedFiles') or 'all'}")
        if not t.get("disabled") and branch:
            deploying.append(t)
        good = (t.get("filename") == CONFIG and account.startswith("web-api-deployer@") and branch == "^main$")
        record("INFO" if good else "WARNING", "Cloud Build trigger", summary + ("" if good else " (differs from the plan)"))
        if t.get("name") == "deploy-web-api" and not approval:
            record("WARNING", "Cloud Build trigger", "deploy-web-api runs without approval: every matching push deploys")
    if len(deploying) > 1:
        record("FAIL", "Cloud Build trigger", f"{len(deploying)} enabled push triggers: one push would start several builds")
    connections = gcloud("builds", "connections", "list", "--region", REGION, *p)
    if connections is not None:
        for c in connections:
            state = (c.get("installationState") or {}).get("stage", "unknown")
            record("INFO", "Cloud Build connection", f"{c.get('name', '').rsplit('/', 1)[-1]}: {state}")
    services = gcloud("run", "services", "list", "--region", REGION, *p)
    if services is not None:
        record("INFO", "Cloud Run", f"{len(services)} service(s) in {REGION} (none expected before the first deploy)")


def post_deploy(project: str) -> None:
    """After the first deploy: the service, its identity, secret names, the AI switch and recent errors."""
    p = ("--project", project)
    runtime = f"web-api-runtime@{project}.iam.gserviceaccount.com"
    svc = gcloud("run", "services", "describe", SERVICE, "--region", REGION, *p)
    if svc is None:
        record("FAIL", "Cloud Run", f"{SERVICE} not found in {REGION}")
        return
    status = svc.get("status", {})
    ready = next((c for c in status.get("conditions", []) if c.get("type") == "Ready"), {})
    record("PASS" if ready.get("status") == "True" else "FAIL", "Cloud Run",
           f"Ready={ready.get('status')} {ready.get('message', '')[:200]}".strip())
    record("INFO", "Cloud Run", f"URL {status.get('url')}; latest ready revision {status.get('latestReadyRevisionName')}")
    template = svc.get("spec", {}).get("template", {})
    spec, notes = template.get("spec", {}), template.get("metadata", {}).get("annotations", {})
    record("PASS" if spec.get("serviceAccountName") == runtime else "FAIL", "Runtime identity",
           f"service account {spec.get('serviceAccountName')}")
    container = (spec.get("containers") or [{}])[0]
    env = {e["name"]: e for e in container.get("env", [])}
    secret_refs = {name: e["valueFrom"]["secretKeyRef"] for name, e in env.items() if "valueFrom" in e}
    expected = {"OPENAI_API_KEY": "web-openai-api-key", "AI_ACCESS_SALT_HEX": "web-ai-access-salt-hex",
                "AI_ACCESS_SCRYPT_HEX": "web-ai-access-scrypt-hex", "WEB_SESSION_SECRET": "web-session-secret"}
    for name, secret in expected.items():
        ref = secret_refs.get(name)
        ok = bool(ref) and ref.get("name") == secret
        record("PASS" if ok else "FAIL", "Secret integration",
               f"{name} <- {ref.get('name') if ref else 'NOT a secret reference'}:{ref.get('key') if ref else ''}")
    leaked = [n for n in expected if n in env and "value" in env[n]]
    if leaked:
        record("FAIL", "Secret integration", f"set as plain values: {leaked}")
    ai = (env.get("AI_REAL_PROVIDER_ENABLED") or {}).get("value", "")
    record("PASS" if ai.lower() not in ("1", "true") else "FAIL", "AI switch", f"AI_REAL_PROVIDER_ENABLED={ai!r} (must stay off)")
    limits = container.get("resources", {}).get("limits", {})
    record("PASS" if limits.get("memory") == "2Gi" else "WARNING", "Resources", f"memory {limits.get('memory')}, cpu {limits.get('cpu')}")
    record("PASS" if notes.get("autoscaling.knative.dev/maxScale") == "1" else "FAIL", "Resources",
           f"max instances {notes.get('autoscaling.knative.dev/maxScale')}")
    record("PASS" if notes.get("run.googleapis.com/cpu-throttling") == "false" else "WARNING", "Resources",
           f"cpu-throttling {notes.get('run.googleapis.com/cpu-throttling')} (false = CPU always allocated)")
    policy = gcloud("run", "services", "get-iam-policy", SERVICE, "--region", REGION, *p)
    if policy is not None:
        public = any("allUsers" in b.get("members", []) for b in policy.get("bindings", [])
                     if b.get("role") == "roles/run.invoker")
        record("PASS" if public else "WARNING", "Access", "public (allUsers may invoke)" if public else "not public")
    logs = gcloud("logging", "read", f'resource.type="cloud_run_revision" AND resource.labels.service_name="{SERVICE}" '
                  "AND severity>=WARNING", "--freshness", "2h", "--limit", "20", *p)
    if logs is not None:
        record("PASS" if not logs else "WARNING", "Logs", f"{len(logs)} warning/error entries in the last 2 h")
        for entry in logs[:5]:
            text = entry.get("textPayload") or json.dumps(entry.get("jsonPayload", {}))[:200]
            record("INFO", "Logs", f"{entry.get('severity')}: {text[:200]}")

def main() -> int:
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] != "--post-deploy"):
        print("Usage: python3 audit_readonly.py <project-id> [--post-deploy]")
        return 2
    (post_deploy if len(sys.argv) == 3 else audit)(sys.argv[1])
    order = {"FAIL": 0, "WARNING": 1, "PASS": 2, "INFO": 3}
    for status, area, text in sorted(results, key=lambda r: order[r[0]]):
        print(f"[{status}] {area}: {text}")
    counts = {s: sum(1 for r in results if r[0] == s) for s in order}
    print(f"\nSummary: {counts['FAIL']} FAIL, {counts['WARNING']} WARNING, {counts['PASS']} PASS, {counts['INFO']} INFO")
    print("No secret value was read. No resource or policy was changed.")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
