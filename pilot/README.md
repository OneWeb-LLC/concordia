# Concordia protected Vercel pilot (ONE-1043)

Minimal FastAPI shell around the real `gdm-concordia` engine. Deploy on the **One Web LLC** (`oweb`) Vercel team with **Deployment Protection** enabled so only authenticated team members can trigger LLM-backed runs.

## Scenario

Synthetic kitchen dialogue: **Alice**, **Bob**, and a **dialogic** game master (`formative_memories_initializer` + `dialogic__GameMaster`), sequential engine, default **2** player steps.

## Environment

| Variable | Purpose |
|----------|---------|
| `CONCORDIA_API_KEY` or `GOOGLE_API_KEY` | Provider key (never commit) |
| `CONCORDIA_API_TYPE` | Default `google_aistudio` |
| `CONCORDIA_MODEL_NAME` | Default `gemini-2.0-flash` |
| `CONCORDIA_PILOT_MAX_STEPS` | Cap 4 |
| `CONCORDIA_PILOT_MAX_LLM_CALLS` | Cap 120 |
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