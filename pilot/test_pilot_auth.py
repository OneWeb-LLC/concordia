# Copyright 2026 One Web LLC. SPDX-License-Identifier: Apache-2.0

import importlib
import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(name="client")
def client_fixture(monkeypatch):
  monkeypatch.setenv("CONCORDIA_PILOT_MOCK", "1")
  monkeypatch.setenv("CONCORDIA_PILOT_LOGIN_EMAIL", "founder@example.com")
  monkeypatch.setenv("CONCORDIA_PILOT_LOGIN_PASSWORD", "secret-pass")
  monkeypatch.setenv("CONCORDIA_PILOT_SESSION_SECRET", "test-session-secret-key")
  monkeypatch.delenv("CONCORDIA_PILOT_AUTH_DISABLED", raising=False)
  import pilot.app.main as main_mod

  importlib.reload(main_mod)
  return TestClient(main_mod.app)


def test_anonymous_redirects_to_login(client):
  res = client.get("/", follow_redirects=False)
  assert res.status_code == 303
  assert res.headers["location"].startswith("/login")


def test_login_and_access_home(client):
  bad = client.post(
      "/api/login",
      json={"email": "founder@example.com", "password": "wrong"},
  )
  assert bad.status_code == 401
  ok = client.post(
      "/api/login",
      json={"email": "founder@example.com", "password": "secret-pass"},
  )
  assert ok.status_code == 200
  home = client.get("/")
  assert home.status_code == 200
  assert "Concordia" in home.text