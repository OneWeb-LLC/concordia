# Concordia protected Vercel pilot (ONE-1043)

Minimal FastAPI shell around the real `gdm-concordia` engine. Uses a **normal email + password sign-in** (session cookie), not Vercel team SSO on the public URL.

## Scenario

Synthetic kitchen dialogue: **Alice**, **Bob**, and a **dialogic** game master (`formative_memories_initializer` + `dialogic__GameMaster`), sequential engine, default **2** player steps.

## Environment

| Variable | Purpose |
|----------|---------|
| `AI_GATEWAY_API_KEY` | **Preferred on Vercel:** routes via [AI SDK + Gateway](https://vercel.com/docs/ai-gateway/sdks-and-apis/ai-sdk-python) (`pip install ai`) |
| `CONCORDIA_MODEL_NAME` | Gateway slug, default `google/gemini-2.0-flash` |
| `CONCORDIA_PILOT_OPENAI_CLIENT` | `1` forces legacy OpenAI client to `https://ai-gateway.vercel.sh/v1` |
| `CONCORDIA_API_KEY` or `GOOGLE_API_KEY` | Direct provider BYOK (skip gateway) |
| `OPENAI_API_KEY` | Direct OpenAI BYOK |
| `CONCORDIA_API_TYPE` | Default `google_aistudio` when not using gateway |
| `CONCORDIA_PILOT_MAX_STEPS` | Cap 4 |
| `CONCORDIA_PILOT_MAX_LLM_CALLS` | Cap 120 |
| `CONCORDIA_PILOT_LOGIN_EMAIL` | Allowed user email |
| `CONCORDIA_PILOT_LOGIN_PASSWORD` | Password (set in Vercel only) |
| `CONCORDIA_PILOT_SESSION_SECRET` | Random secret for session cookies |
| `CONCORDIA_PILOT_AUTH_DISABLED` | `1` to skip login (local/CI only) |
| `CONCORDIA_PILOT_MOCK` | `1` for `NoLanguageModel` (CI/local) |
| `CONCORDIA_PILOT_DISABLE_RUN` | `1` to block `/api/run` |

## Local

```bash
pip install -r pilot/requirements.txt && pip install --no-deps .
CONCORDIA_PILOT_MOCK=1 pytest pilot/test_pilot_scenario.py
uvicorn pilot.app.main:app --reload --port 8787
```

## Vercel

Project **root directory**: `pilot`. Uses `app/main.py` (FastAPI) with `maxDuration` 300s and aggressive `excludeFiles` so the function bundle omits large `examples/` data.

Apache-2.0 notices: Concordia © DeepMind; pilot additions © One Web LLC.