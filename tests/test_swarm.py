#!/usr/bin/env python3
"""
Unit and integration tests for Zoth Swarm Multiplexer (zoth-swarm-multiplexer).
"""

import sys
import os
import json
import pytest

# Ensure parent directory is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from swarm_daemon import SwarmMultiplexerEngine, PANTHEON_AGENTS, CADRES
from mcp_server import handle_rpc

@pytest.fixture
def engine():
    return SwarmMultiplexerEngine()

def test_engine_initialization(engine):
    state = engine.get_state()
    assert state["status"] == "online"
    assert state["total_agents"] == 21
    assert len(state["agents"]) == 21
    assert "Architects" in state["cadres"]
    assert "AZOTH" in state["agents"]
    assert "MERCURY" in state["agents"]
    assert "AETHER" in state["agents"]

def test_agent_schema_integrity(engine):
    state = engine.get_state()
    agents = state["agents"]
    required_keys = ["id", "name", "role", "cadre", "pet", "harness", "model", "pwd", "status", "logs", "memory_score", "synapses"]
    for aid, a in agents.items():
        for k in required_keys:
            assert k in a, f"Agent {aid} missing key {k}"
        assert a["cadre"] in CADRES

def test_execute_single_agent(engine):
    res = engine.execute_command("AZOTH", "status")
    assert res["success"] is True
    assert res["agent_id"] == "AZOTH"
    assert "OK" in res["output"]

    # Verify log was appended
    state = engine.get_state()
    agent_logs = state["agents"]["AZOTH"]["logs"]
    assert len(agent_logs) >= 3  # system init + user + assistant
    assert any("$ status" in l["text"] for l in agent_logs)

def test_broadcast_all_agents(engine):
    res = engine.broadcast("verify zero-egress", "All")
    assert res["success"] is True
    assert res["dispatched_count"] == 21
    assert len(res["results"]) == 21
    assert "AZOTH" in res["results"]
    assert res["results"]["AZOTH"]["success"] is True

def test_broadcast_specific_cadre(engine):
    res = engine.broadcast("status", "Security")
    assert res["success"] is True
    assert res["broadcast_cadre"] == "Security"
    # Security has 4 agents: LYCAN, ONYX, SCORPIUS, PIXEL-SHIBA
    assert res["dispatched_count"] == 4
    for aid in ["LYCAN", "ONYX", "SCORPIUS", "PIXEL-SHIBA"]:
        assert aid in res["results"]

def test_switch_harness_and_model(engine):
    res_h = engine.switch_harness("MERCURY", "hermes-agent")
    assert res_h["success"] is True
    assert res_h["harness"] == "hermes-agent"

    res_m = engine.switch_model("MERCURY", "hermes-3:70b")
    assert res_m["success"] is True
    assert res_m["model"] == "hermes-3:70b"

    state = engine.get_state()
    agent = state["agents"]["MERCURY"]
    assert agent["harness"] == "hermes-agent"
    assert agent["model"] == "hermes-3:70b"

def test_set_pwd(engine):
    new_dir = "/tmp/zoth-sandbox"
    res = engine.set_pwd("CHRONOS", new_dir)
    assert res["success"] is True
    assert res["pwd"] == new_dir

    state = engine.get_state()
    assert state["agents"]["CHRONOS"]["pwd"] == new_dir

def test_sync_memory(engine):
    res = engine.sync_memory("AZOTH")
    assert res["success"] is True
    assert res["synced_agents"] == 1

    res_all = engine.sync_memory(None)
    assert res_all["success"] is True
    assert res_all["synced_agents"] == 21

def test_mcp_initialize():
    req = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    res = handle_rpc(req)
    assert res["id"] == 1
    assert res["result"]["protocolVersion"] == "2024-11-05"
    assert res["result"]["serverInfo"]["name"] == "zoth-swarm-multiplexer"

def test_mcp_tools_list():
    req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    res = handle_rpc(req)
    assert res["id"] == 2
    tools = res["result"]["tools"]
    tool_names = [t["name"] for t in tools]
    assert "swarm_list_agents" in tool_names
    assert "swarm_execute" in tool_names
    assert "swarm_broadcast" in tool_names
    assert "swarm_switch_harness" in tool_names
    assert "swarm_set_pwd" in tool_names

def test_mcp_call_swarm_list_agents():
    req = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "swarm_list_agents",
            "arguments": {"cadre": "Architects"}
        }
    }
    res = handle_rpc(req)
    assert res["id"] == 3
    data = json.loads(res["result"]["content"][0]["text"])
    assert data["cadre"] == "Architects"
    assert data["total"] == 6

def test_mcp_call_swarm_execute():
    req = {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "swarm_execute",
            "arguments": {"agent_id": "AZOTH", "command": "status"}
        }
    }
    res = handle_rpc(req)
    assert res["id"] == 4
    data = json.loads(res["result"]["content"][0]["text"])
    assert data["success"] is True
    assert data["agent_id"] == "AZOTH"


# --- audit #153: fleet guards + metachar containment ---------------------

import http.client as _http_client
import threading as _threading
from http.server import ThreadingHTTPServer as _ThreadingHTTPServer

from swarm_daemon import SwarmHTTPHandler


def test_no_inline_handlers_csp_delegation_both_pages():
    import pathlib
    import re
    for name in ("index.html", "public/index.html"):
        html = pathlib.Path(__file__).resolve().parent.parent.joinpath(name).read_text()
        hits = re.findall(r"\son(?:click|dblclick|keydown|keyup|keypress|change|input|submit|focus|blur|load|error)\s*=", html)
        assert not hits, f"{name} has inline handlers {hits}; must use delegation"
        for action in ("toggle-theme", "tutorial-open", "tutorial-close", "sync-mem",
                       "export-log", "broadcast", "cadre", "chpwd", "run", "quick", "copy-sol",
                       "harness", "hmodel", "send"):
            assert f'data-action="{action}"' in html, f"{name} missing {action}"
        assert "addEventListener('click'" in html
        assert "addEventListener('keydown'" in html
        assert "addEventListener('change'" in html


def test_pane_search_wired_both_pages():
    import pathlib
    for name in ("index.html", "public/index.html"):
        html = pathlib.Path(__file__).resolve().parent.parent.joinpath(name).read_text()
        assert 'id="pane-search"' in html, f"{name} missing search input"
        assert 'id="pane-search-count"' in html, f"{name} missing match counter"
        for token in ("function paneMatches", "function applyPaneSearch",
                      "search-dim", "card-${agent.id}", "agentLogs[agent.id]"):
            assert token in html, f"{name} missing {token}"


def test_no_wildcard_cors_in_handler():
    import pathlib
    src = pathlib.Path(__file__).resolve().parent.parent.joinpath("swarm_daemon.py").read_text()
    assert 'Allow-Origin", "*"' not in src
    assert "frame-ancestors 'self'" in src
    assert "MAX_BODY_BYTES = 65536" in src


def test_metachar_command_falls_through_to_simulation(engine, tmp_path):
    probe = tmp_path / "pwned"
    res = engine.execute_command("AZOTH", f"ls {tmp_path}; touch {probe}")
    assert not probe.exists(), "metachar command must not execute"
    assert res["success"] is True
    out = res["output"]
    assert "HARNESS" in out or "acknowledged" in out


def test_plain_safe_command_still_executes(engine, tmp_path):
    res = engine.execute_command("AZOTH", f"ls {tmp_path}")
    assert res["success"] is True


def _serve_ephemeral(engine, port):
    SwarmHTTPHandler.engine = engine
    srv = _ThreadingHTTPServer(("127.0.0.1", port), SwarmHTTPHandler)
    t = _threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def _raw(port, method, target, origin=None, body=None):
    conn = _http_client.HTTPConnection("127.0.0.1", port, timeout=5.0)
    hdrs = {}
    if origin is not None:
        hdrs["Origin"] = origin
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        hdrs["Content-Type"] = "application/json"
        hdrs["Content-Length"] = str(len(data))
    conn.request(method, target, body=data, headers=hdrs)
    resp = conn.getresponse()
    payload = resp.read()
    headers = dict(resp.getheaders())
    conn.close()
    return resp.status, headers, payload


def test_ephemeral_http_fleet_matrix(engine):
    srv = _serve_ephemeral(engine, 18099)
    try:
        status, headers, body = _raw(18099, "GET", "/health", origin="http://127.0.0.1:3000")
        assert status == 200
        assert b"swarm" in body.lower() or b"online" in body.lower()
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert "frame-ancestors 'self'" in headers.get("Content-Security-Policy", "")
        assert headers.get("Referrer-Policy") == "no-referrer"
        assert "X-Frame-Options" not in headers
        assert headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:3000"

        _, h2, _ = _raw(18099, "GET", "/health", origin="https://evil.example")
        assert "Access-Control-Allow-Origin" not in h2

        s3, h3, _ = _raw(18099, "GET", "/no-such-route-xyz")
        assert s3 == 404
        assert h3.get("X-Content-Type-Options") == "nosniff"

        s4, _, _ = _raw(18099, "POST", "/api/swarm/execute", body="{not json")
        assert s4 == 400

        s5, _, _ = _raw(18099, "POST", "/api/swarm/execute",
                        body="{" + '"command":"x",' + '"pad":"' + "y" * 70000 + '"}')
        assert s5 == 413

        s6, _, good = _raw(18099, "POST", "/api/swarm/execute",
                           body=json.dumps({"agent_id": "AZOTH", "command": "tell me a story"}))
        assert s6 == 200
        assert json.loads(good.decode())["success"] is True
    finally:
        srv.shutdown()
        srv.server_close()
