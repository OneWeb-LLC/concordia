# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0
"""FastAPI entrypoint for the Concordia protected Vercel pilot (ONE-1043)."""

from __future__ import annotations

import html
import os
import sys
import traceback
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
  sys.path.insert(0, str(_ROOT))

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse

import model_setup
import scenario

app = FastAPI(
    title="Concordia Pilot",
    description=(
        "Protected evaluation UI for bounded Concordia generative-agent "
        "simulations. Apache-2.0; synthetic agents only."
    ),
    version="0.1.0",
)


def _page() -> str:
  limits = model_setup.pilot_limits()
  status = model_setup.model_status()
  notice = (
      "Deployment must use Vercel Authentication (founder/team login). "
      "Model access is disabled without configured credentials."
  )
  return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Concordia protected pilot</title>
  <style>
    :root {{
      font-family: system-ui, sans-serif;
      background: #0f1419;
      color: #e7ecf3;
    }}
    body {{ max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }}
    h1 {{ font-size: 1.4rem; }}
    button {{
      background: #3d7eff; color: #fff; border: 0; padding: .6rem 1rem;
      border-radius: 6px; cursor: pointer; font-size: 1rem;
    }}
    button:disabled {{ opacity: .5; cursor: not-allowed; }}
    pre {{
      background: #1a2332; padding: 1rem; overflow: auto;
      border-radius: 8px; font-size: .85rem;
    }}
    .meta {{ opacity: .85; font-size: .9rem; }}
    .license {{ margin-top: 2rem; font-size: .75rem; opacity: .7; }}
  </style>
</head>
<body>
  <h1>Concordia — protected simulation pilot</h1>
  <p class="meta">{html.escape(notice)}</p>
  <p class="meta">
    Scenario: synthetic kitchen dialogue — Alice &amp; Bob, dialogic game master.
    Bounded to {limits["max_steps"]} player steps and {limits["max_llm_calls"]} LLM calls.
  </p>
  <p class="meta" id="model-status"></p>
  <button id="run">Run bounded simulation</button>
  <pre id="out">Click run to execute a real Concordia engine loop.</pre>
  <p class="license">
    Concordia © DeepMind Technologies Limited, licensed under Apache-2.0.
    Pilot UI © One Web LLC. No real user data.
  </p>
  <script>
    const statusEl = document.getElementById('model-status');
    const outEl = document.getElementById('out');
    const btn = document.getElementById('run');
    fetch('/api/status').then(r => r.json()).then(s => {{
      statusEl.textContent = 'Model: ' + s.model_name + ' (' + s.api_type + ')'
        + (s.mock_mode ? ' [mock]' : '') + ' · key configured: ' + s.api_key_configured;
    }}).catch(() => {{
      statusEl.textContent = 'Could not load /api/status';
    }});
    btn.addEventListener('click', async () => {{
      btn.disabled = true;
      outEl.textContent = 'Running…';
      try {{
        const res = await fetch('/api/run', {{ method: 'POST' }});
        const body = await res.json();
        outEl.textContent = JSON.stringify(body, null, 2);
      }} catch (e) {{
        outEl.textContent = String(e);
      }} finally {{
        btn.disabled = false;
      }}
    }});
  </script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
  return HTMLResponse(_page())


@app.get("/api/status")
def api_status() -> dict[str, object]:
  return {
      "service": "concordia-pilot",
      "engine": "gdm-concordia",
      "limits": model_setup.pilot_limits(),
      **model_setup.model_status(),
  }


@app.get("/api/health")
def health() -> dict[str, str]:
  return {"status": "ok"}


@app.post("/api/run")
def api_run() -> JSONResponse:
  """Execute one bounded simulation. Caller must pass Vercel deployment protection."""
  if os.environ.get("CONCORDIA_PILOT_DISABLE_RUN", "").lower() in (
      "1",
      "true",
      "yes",
  ):
    raise HTTPException(status_code=503, detail="Pilot runs are temporarily disabled.")

  try:
    model, embedder = model_setup.build_model_and_embedder()
    limits = model_setup.pilot_limits()
    result = scenario.run_bounded(
        model,
        embedder,
        max_steps=limits["max_steps"],
        max_llm_calls=limits["max_llm_calls"],
    )
    return JSONResponse(
        {
            "ok": True,
            "limits": limits,
            "model": model_setup.model_status(),
            "simulation": result,
        }
    )
  except RuntimeError as err:
    raise HTTPException(status_code=503, detail=str(err)) from err
  except Exception as err:  # pylint: disable=broad-except
    return JSONResponse(
        status_code=500,
        content={
            "ok": False,
            "error": str(err),
            "trace": traceback.format_exc()[-4000:],
        },
    )