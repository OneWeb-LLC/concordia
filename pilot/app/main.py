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

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

import model_setup
import scenario

from app import auth

app = FastAPI(
    title="Concordia Pilot",
    description=(
        "Protected evaluation UI for bounded Concordia generative-agent "
        "simulations. Apache-2.0; synthetic agents only."
    ),
    version="0.2.0",
)
app.add_middleware(
    SessionMiddleware,
    secret_key=auth.session_secret(),
    session_cookie="concordia_pilot_session",
    max_age=60 * 60 * 24 * 14,
    same_site="lax",
    https_only=os.environ.get("VERCEL") == "1",
)


class LoginBody(BaseModel):
  email: str = Field(min_length=3, max_length=254)
  password: str = Field(min_length=1, max_length=256)


def _login_page(*, error: str | None = None, next_path: str = "/") -> str:
  err = f'<p class="error">{html.escape(error)}</p>' if error else ""
  nxt = html.escape(next_path)
  return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Sign in — Concordia pilot</title>
  <style>
    :root {{
      font-family: system-ui, sans-serif;
      background: #0f1419;
      color: #e7ecf3;
    }}
    body {{ max-width: 24rem; margin: 4rem auto; padding: 0 1rem; }}
    h1 {{ font-size: 1.25rem; font-weight: 600; }}
    label {{ display: block; margin: .75rem 0 .25rem; font-size: .9rem; }}
    input {{
      width: 100%; box-sizing: border-box; padding: .55rem .65rem;
      border-radius: 6px; border: 1px solid #3a4a63; background: #1a2332;
      color: #e7ecf3; font-size: 1rem;
    }}
    button {{
      margin-top: 1rem; width: 100%;
      background: #3d7eff; color: #fff; border: 0; padding: .65rem 1rem;
      border-radius: 6px; cursor: pointer; font-size: 1rem;
    }}
    .error {{ color: #ff8a8a; font-size: .9rem; }}
    .meta {{ opacity: .75; font-size: .85rem; margin-top: 1.5rem; }}
  </style>
</head>
<body>
  <h1>Sign in</h1>
  <p class="meta">Concordia simulation pilot (team access only).</p>
  {err}
  <form method="post" action="/api/login">
    <input type="hidden" name="next" value="{nxt}" id="next" />
    <label for="email">Email</label>
    <input id="email" name="email" type="email" autocomplete="username" required />
    <label for="password">Password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required />
    <button type="submit">Sign in</button>
  </form>
  <script>
    document.querySelector('form').addEventListener('submit', async (e) => {{
      e.preventDefault();
      const fd = new FormData(e.target);
      const res = await fetch('/api/login', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          email: fd.get('email'),
          password: fd.get('password'),
        }}),
      }});
      const next = fd.get('next') || '/';
      if (res.ok) {{
        location.href = next;
        return;
      }}
      const body = await res.json().catch(() => ({{}}));
      location.href = '/login?error=' + encodeURIComponent(body.detail || 'Sign in failed')
        + '&next=' + encodeURIComponent(next);
    }});
  </script>
</body>
</html>"""


def _page(user_email: str) -> str:
  limits = model_setup.pilot_limits()
  notice = "Signed in as " + html.escape(user_email) + ". "
  notice += (
      "Simulation uses synthetic agents only; runs are bounded to limit cost."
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
    button.secondary {{
      background: transparent; color: #9fb4d9; border: 1px solid #3a4a63;
      margin-left: .5rem;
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
  <p class="meta">{notice}</p>
  <p class="meta">
    Scenario: synthetic kitchen dialogue — Alice &amp; Bob, dialogic game master.
    Bounded to {limits["max_steps"]} player steps and {limits["max_llm_calls"]} LLM calls.
  </p>
  <p class="meta" id="model-status"></p>
  <button id="run">Run bounded simulation</button>
  <button type="button" class="secondary" id="logout">Sign out</button>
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
    document.getElementById('logout').addEventListener('click', async () => {{
      await fetch('/api/logout', {{ method: 'POST' }});
      location.href = '/login';
    }});
  </script>
</body>
</html>"""


@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request, error: str | None = None, next: str = "/") -> HTMLResponse:
  if auth.is_authenticated(request):
    return RedirectResponse(url=next or "/", status_code=303)
  return HTMLResponse(_login_page(error=error, next_path=next or "/"))


@app.post("/api/login")
async def api_login(body: LoginBody, request: Request) -> JSONResponse:
  if not auth.login_configured() and not auth.auth_disabled():
    raise HTTPException(status_code=503, detail="Login is not configured on this deployment.")
  if not auth.verify_credentials(body.email, body.password):
    raise HTTPException(status_code=401, detail="Invalid email or password.")
  auth.login_session(request, str(body.email))
  return JSONResponse({"ok": True})


@app.post("/api/logout")
def api_logout(request: Request) -> JSONResponse:
  auth.logout_session(request)
  return JSONResponse({"ok": True})


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
  redirect = auth.redirect_if_anonymous(request)
  if redirect:
    return redirect
  if not auth.login_configured() and not auth.auth_disabled():
    return HTMLResponse(
        "Pilot login is not configured on this deployment.",
        status_code=503,
    )
  user = auth.current_user(request) or ""
  return HTMLResponse(_page(user))


@app.get("/api/status")
def api_status(user: str = Depends(auth.require_user)) -> dict[str, object]:
  return {
      "service": "concordia-pilot",
      "engine": "gdm-concordia",
      "user": user,
      "limits": model_setup.pilot_limits(),
      **model_setup.model_status(),
  }


@app.get("/api/health")
def health() -> dict[str, str]:
  return {"status": "ok"}


@app.post("/api/run")
def api_run(user: str = Depends(auth.require_user)) -> JSONResponse:
  """Execute one bounded simulation (requires app session login)."""
  del user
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