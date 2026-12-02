#!/usr/bin/env python3
"""Validate the engineering handoff, not an implemented or deployed application.

Optional --compose /path/to/docker-compose validates both compositions using
ephemeral, explicitly synthetic variables. No engine, database or network is
started. The expanded configuration and synthetic credentials are never printed.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import hmac
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHECKS: list[str] = []


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def read_json(relative: str):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def validate_json_and_contracts() -> None:
    # Scan only handoff paths: after bootstrap the original repository is larger.
    paths = [* (ROOT / "config").glob("*.json"),
             * (ROOT / "contracts").rglob("*.json"),
             * (ROOT / "docs/broker-b/evidence").glob("*.json")]
    for path in paths:
        json.loads(path.read_text(encoding="utf-8"))
    lock = read_json("config/sources.lock.json")
    for key in ("broker", "jrconversa", "waha", "gows", "whatsmeow"):
        require(bool(re.fullmatch(r"[a-f0-9]{40}", lock[key]["commit"])), f"Invalid source commit: {key}")
    for item in lock["images"].values():
        require(bool(re.search(r"@sha256:[a-f0-9]{64}$", item["reference"])), "Unpinned WAHA image")
    features = read_json("docs/broker-b/evidence/broker-feature-map.json")
    require(features["moduleCount"] == len(features["modules"]) == 31, "Broker feature coverage changed")
    cap = read_json("contracts/waha/capabilities.json")
    require(len(cap["capabilities"]) == 35, "WAHA category inventory changed")
    endpoints = read_json("contracts/waha/endpoint-inventory.json")
    require(endpoints["core_route_count"] == len(endpoints["core_routes"]) == 182, "WAHA route inventory changed")

    vector = read_json("contracts/jrconversa/contract-vector.json")["live_ingress"]
    envelope = dict(vector["persist_request"]["json"])
    request_hash = envelope.pop("request_hash")
    canonical = json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    require(canonical == vector["canonical_utf8_without_request_hash"], "JR canonical JSON mismatch")
    require(hashlib.sha256(canonical.encode()).hexdigest() == request_hash == vector["sha256"], "JR request hash mismatch")
    require(vector["persisted_receipt"]["request_hash"] == request_hash, "JR receipt mismatch")
    fixture = read_json("contracts/waha/webhook-hmac-fixture.json")
    digest = hmac.new(fixture["synthetic_test_key"].encode(), fixture["body_utf8_without_trailing_newline"].encode(), hashlib.sha512).hexdigest()
    require(hmac.compare_digest(digest, fixture["headers"]["X-Webhook-Hmac"]), "WAHA raw-body HMAC mismatch")
    CHECKS.append(f"{len(paths)} JSON files, source pins, inventories and two cryptographic contract vectors")


def validate_acceptance() -> None:
    with (ROOT / "docs/broker-b/acceptance-matrix.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    require(len(rows) >= 79, "Acceptance scenarios missing")
    require(len({row["id"] for row in rows}) == len(rows), "Duplicate acceptance IDs")
    state = read_json("config/sources.lock.json")["state"]
    if not state["adapter_implemented"]:
        require(all(row["status"] == "PENDING" and not row["evidence"] for row in rows), "Unimplemented handoff must not claim application acceptance")
    CHECKS.append(f"{len(rows)} distinct acceptance scenarios; status consistent with implementation state")


def validate_links() -> None:
    roots = [ROOT / "README.md", ROOT / "INIT.md", ROOT / "ROADMAP.md", ROOT / "TASKS.md"]
    paths = roots + list((ROOT / "docs/broker-b").rglob("*.md")) + list((ROOT / "docs/superpowers/plans").glob("*broker-b*.md"))
    count = 0
    for path in paths:
        text = re.sub(r"```[\s\S]*?```", "", path.read_text(encoding="utf-8"))
        for target in re.findall(r"\[[^\]\n]+\]\(([^)]+)\)", text):
            target = target.strip().split(' "', 1)[0]
            if target.startswith(("#", "http:", "https:", "mailto:")):
                continue
            relative = unquote(urlsplit(target).path)
            if not relative:
                continue
            require((path.parent / relative).exists(), f"Broken local link: {path.relative_to(ROOT)} -> {target}")
            count += 1
    CHECKS.append(f"{count} local document links")


def load_compose(relative: str) -> dict:
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


def validate_composition_invariants() -> None:
    target = load_compose("deploy/broker-b/compose.target.yaml")
    services = target["services"]
    require(len(services) == 17, "Expected complete 17-service target")
    with (ROOT / "deploy/broker-b/services.csv").open(newline="", encoding="utf-8") as handle:
        inventory = list(csv.DictReader(handle))
    require({row["service"] for row in inventory} == set(services), "Service CSV drift")
    for name, service in services.items():
        require(not service.get("ports"), f"Unexpected host port publication: {name}")
        if name != "web":
            require("dokploy-network" not in service.get("networks", []), f"Unexpected public network: {name}")
    require("dokploy-network" in services["web"]["networks"], "Web lacks public proxy network")
    require(target["networks"]["backend"].get("internal") is True, "Backend must be private")
    for name in ("api", "worker", "scheduler-worker", "history-import-worker", "lifecycle-worker"):
        env = services[name]["environment"]
        require(env["QR_ENGINE_KIND"] == "WAHA_GOWS", f"Provider selection missing for {name}")
        require("WAHA_API_KEY" in env, f"WAHA runtime wiring missing for {name}")
    require(not services["history-import-worker"].get("profiles"), "Durable LIVE consumer must not be optional")
    require("HISTORY_SYNC_SOURCE_KEY" in services["history-import-worker"]["environment"], "Incorrect baseline history key name")
    for name in ("migrate", "engine-register"):
        require("maintenance" in services[name].get("profiles", []), f"Maintenance gate missing: {name}")
    for relative in ("deploy/waha/compose.yaml", "deploy/broker-b/compose.target.yaml"):
        service = load_compose(relative)["services"]["waha"]
        env = service["environment"]
        require(not service.get("ports") and not service.get("labels"), "WAHA must remain private")
        for key in ("WAHA_APPS_ENABLED", "WAHA_DASHBOARD_ENABLED", "WHATSAPP_SWAGGER_ENABLED", "WHATSAPP_RESTART_ALL_SESSIONS", "WAHA_WORKER_RESTART_SESSIONS"):
            require(env[key] == "false", f"Unsafe pilot default: {key}")
        require(env["WHATSAPP_START_SESSION"] == "", "Unexpected session autostart")
        require(env["WHATSAPP_FILES_LIFETIME"] == "0", "Media expiry conflicts with custody gate")
        require(env["WHATSAPP_DEFAULT_ENGINE"] == "GOWS", "Incorrect engine")
    engine = services["waha"]["environment"]
    require(engine["JRC_GOWS_JOURNAL_REQUIRED"] == "true", "Journal requirement missing")
    require("JRC_GOWS_JOURNAL_ENCRYPTION_KEY" in engine, "Origin encryption missing")
    CHECKS.append("Two YAML compositions; 17 services, private topology, ownership-safe defaults and worker wiring")


def synthetic_env(compose: Path) -> str:
    # Everything below is disposable test input; no local/process .env is read.
    variables = set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)", compose.read_text()))
    values = {name: "synthetic-validation-only" for name in variables}
    for line in compose.with_name(".env.example").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            if value:
                values[key] = value
    for name in variables:
        if name.endswith("_IMAGE") and not values[name].startswith("docker.io/"):
            values[name] = "example.invalid/broker-b/validation:local"
    values.update({
        "WAHA_API_KEY": "synthetic-validation-only",
        "WAHA_API_KEY_HASH": "sha512:" + hashlib.sha512(b"synthetic-validation-only").hexdigest(),
        "HISTORY_SYNC_SOURCE_KEY": base64.b64encode(bytes(range(32))).decode(),
        "JRC_GOWS_JOURNAL_ENCRYPTION_KEY": base64.b64encode(bytes(range(32, 64))).decode(),
    })
    return "\n".join(f"{key}={value}" for key, value in sorted(values.items())) + "\n"


def validate_with_compose(executable: str) -> None:
    # --env-file replaces default dotenv loading; child environment is restricted.
    import os
    child_env = {key: value for key, value in os.environ.items() if key in ("PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP")}
    for relative in ("deploy/waha/compose.yaml", "deploy/broker-b/compose.target.yaml"):
        path = ROOT / relative
        with tempfile.TemporaryDirectory(prefix="broker-b-compose-validation-") as scratch:
            env_path = Path(scratch) / "synthetic.env"
            env_path.write_text(synthetic_env(path), encoding="utf-8")
            result = subprocess.run([executable, "--project-directory", scratch, "--env-file", str(env_path), "-f", str(path), "--profile", "*", "config", "--quiet"], env=child_env, capture_output=True, text=True, check=False)
            require(result.returncode == 0, f"Compose config failed for {relative}; inspect privately using synthetic variables")
    CHECKS.append("Compose CLI config --quiet accepted both files with all profiles and synthetic variables; no runtime started")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose", help="Standalone docker-compose binary; optional")
    args = parser.parse_args()
    validate_json_and_contracts()
    validate_acceptance()
    validate_links()
    validate_composition_invariants()
    if args.compose:
        validate_with_compose(args.compose)
    print(json.dumps({"result": "PASS", "scope": "static handoff and synthetic contracts only", "checks": CHECKS, "application_runtime_validated": False}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
