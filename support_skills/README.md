# Support Skills: Agent Workspace Files

These are ready-to-deploy files for operators whose AI agents don't support `clawhub install` or lack file-discovery tools.

## The Problem

Many agent container deployments today have three gaps that block skill adoption:

1. **No `clawhub install`**: the agent doesn't recognize it as a command, especially on smaller local models (e.g., Qwen3 8B).
2. **No file discovery**: agents can't list directory contents. Files added to the workspace after bootstrap are invisible unless explicitly referenced.
3. **No runtime `pip install`**: agent containers typically run with read-only root filesystems. Python packages must be baked into the Docker image at build time.

## What's Here

| File | Purpose | Where to Put It |
|------|---------|-----------------|
| `nostrkey-SKILL.md` | Agent-facing skill definition. Teaches the agent how to use the `nostrkey` SDK: generate keys, sign events, encrypt, import/export. | Copy into agent workspace root |
| `setup-identity.py` | Standalone script the skill file tells the agent to run: creates or restores the identity and saves it encrypted. | Copy into agent workspace root |
| `show-identity.py` | Standalone script that prints the saved npub. No passphrase needed. | Copy into agent workspace root |
| `TOOLS-snippet.md` | A block to paste into your agent's `TOOLS.md` so it knows the skill file exists and where to find it. | Paste into your existing `TOOLS.md` |

## Setup

### Step 1: Install the SDK in your Docker image

Add this to your Dockerfile (before switching to the non-root user):

```dockerfile
RUN pip3 install --no-cache-dir --break-system-packages "nostrkey>=0.3.9"
```

Then rebuild:

```bash
docker compose build --no-cache <your-oc-service> && docker compose up -d <your-oc-service>
```

### Step 2: Copy the skill file and scripts into the workspace

The workspace path varies by deployment. Find yours:

```bash
docker exec <container> find /home -name "BOOTSTRAP.md" -type f 2>/dev/null
```

The directory containing `BOOTSTRAP.md` is your agent workspace root. Copy the skill file and the two scripts there:

```bash
docker cp support_skills/nostrkey-SKILL.md <container>:/path/to/workspace/nostrkey-SKILL.md
docker cp support_skills/setup-identity.py <container>:/path/to/workspace/setup-identity.py
docker cp support_skills/show-identity.py <container>:/path/to/workspace/show-identity.py
```

The skill file and both scripts use the workspace path `/home/openclaw/.openclaw/workspace`. Edit that path in them if yours differs.

Or mount it as a volume in your `docker-compose.yml`:

```yaml
volumes:
  - ./support_skills/nostrkey-SKILL.md:/home/openclaw/.openclaw/workspace/nostrkey-SKILL.md:ro
```

### Step 3: Tell the agent the file exists

Agents can't discover new files on their own. Paste the contents of `TOOLS-snippet.md` into your agent's `TOOLS.md` (in the workspace root). This tells the agent what skills are available and where to find them.

If your agent doesn't have a `TOOLS.md` yet, you can create one, or add the reference to `BOOTSTRAP.md` instead.

### Step 4: Verify

Restart or re-read context, then ask your agent:

> Read your TOOLS.md, then read nostrkey-SKILL.md. What can you do with nostrkey?

If the agent reads the file and explains the SDK, you're good.

## Reusable Pattern

This approach isn't specific to nostrkey. Any agent skill can ship a `support_skills/` folder with the same structure:

```
support_skills/
├── README.md           ← deployment guide (this file)
├── <skill>-SKILL.md    ← agent-facing skill definition
├── *.py                ← standalone scripts the skill file runs (optional)
└── TOOLS-snippet.md    ← paste into TOOLS.md so the agent can find it
```

Until `clawhub install` works reliably across all agent deployments and models, this is the most reliable way to get skills into an agent's hands.
