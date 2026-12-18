"""The web app is fully bilingual (EN/NL): every text the UI shows exists in both languages."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "lokaleai"
LANGS = ("en", "nl")
T_CALL = re.compile(r"\bt\(\s*'([A-Za-z0-9_.]+)'")


def core() -> dict[str, dict[str, str]]:
    return {lang: json.loads((PKG / "static" / "i18n" / f"{lang}.json").read_text()) for lang in LANGS}


def plugin_class_attrs(module: Path) -> dict[str, object]:
    """Literal class attributes (i18n, name, description) of the plugin class in a module."""
    out: dict[str, object] = {}
    for node in ast.walk(ast.parse(module.read_text())):
        if isinstance(node, ast.ClassDef):
            for st in node.body:
                if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name):
                    key = st.targets[0].id
                    if key in ("i18n", "name", "description"):
                        try:
                            out[key] = ast.literal_eval(st.value)
                        except ValueError:
                            pass
    return out


def plugin_modules() -> list[Path]:
    return [p for p in sorted((PKG / "plugins").glob("*.py")) if (PKG / "static" / "plugins" / f"{p.stem}.js").exists()]


def test_core_dictionaries_match():
    d = core()
    assert set(d["en"]) == set(d["nl"])
    assert all(d[lang][k].strip() for lang in LANGS for k in d[lang])


def test_shell_keys_exist():
    d = core()
    used = {k for k in T_CALL.findall((PKG / "static" / "app.js").read_text()) if not k.endswith(("_", "."))}
    assert not sorted(used - set(d["en"]))


def test_plugin_texts_bilingual():
    base = set(core()["en"])
    for mod in plugin_modules():
        attrs = plugin_class_attrs(mod)
        i18n = attrs.get("i18n") or {}
        assert set(i18n.get("en", {})) == set(i18n.get("nl", {})), mod.name
        for key in ("name", "description"):
            if isinstance(attrs.get(key), dict):
                assert set(LANGS) <= set(attrs[key]), f"{mod.name}: {key}"
        used = set(T_CALL.findall((PKG / "static" / "plugins" / f"{mod.stem}.js").read_text()))
        used = {k for k in used if not k.endswith(("_", "."))}  # prefixes such as t('kind_' + kind)
        assert not sorted(used - set(i18n.get("en", {})) - base), mod.name


def test_catalog_manifests_bilingual():
    def walk(x, where):
        if isinstance(x, dict):
            if set(x) & set(LANGS):
                assert set(LANGS) <= set(x), where
                assert all(str(x[lang]).strip() for lang in LANGS), where
            for k, v in x.items():
                walk(v, f"{where}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{where}[{i}]")

    for f in sorted((PKG / "catalog").glob("*/manifest.json")):
        m = json.loads(f.read_text())
        for key in ("name", "description"):
            assert isinstance(m.get(key), dict), f"{f.parent.name}: {key}"
        walk(m, f.parent.name)


def test_catalog_service_texts_follow_ui_language():
    from lokaleai.plugins.services import bilingual, catalog_text

    ct = catalog_text({"catalog": "open-webui"})
    assert set(LANGS) <= set(ct["name"]) and set(LANGS) <= set(ct["purpose"])
    assert bilingual("", ct["purpose"]) == ct["purpose"]
    assert bilingual(ct["purpose"]["en"], ct["purpose"]) == ct["purpose"]  # stored by older versions
    assert bilingual("My own text", ct["purpose"]) == "My own text"
    assert catalog_text({"name": "manual"}) == {}


def test_audit_actions_translated():
    """The audit log on the Admin page shows every action in the UI language."""
    actions: set[str] = set()
    for f in PKG.rglob("*.py"):
        for call in re.findall(r"\baudit\(([^\n]*)", f.read_text()):
            action = call.split(",", 1)[1] if "," in call else ""
            action = re.split(r",\s*[{)]|\)\s*$", action)[0]  # up to the detail dict
            actions |= set(re.findall(r'"([a-z_]+)"', action))  # also "a" if x else "b"
    actions |= {f"service_{a}" for a in ("start", "stop", "restart")}  # f"service_{body.action}"
    assert {"login", "plugin_enabled", "plugin_disabled", "catalog_remove"} <= actions
    d = core()
    for lang in LANGS:
        missing = sorted(a for a in actions if f"audit.{a}" not in d[lang])
        assert not missing, (lang, missing)


def test_error_tails_keep_translated_code():
    """Free-form errors (installer output, Ollama) start with a translated code."""
    from lokaleai.helper import failure_text

    d = core()
    assert failure_text({"ok": False, "code": 1, "out": "boom"}).split(":", 1)[0] == "failed"
    for f in (PKG / "plugins").glob("*.py"):
        s = f.read_text()
        assert "HTTPException(502, res.text" not in s, f.name
        assert '"failed")[-300:]' not in s, f.name
    assert all(f"err.{c}" in d[lang] for c in ("failed", "ollama_error") for lang in LANGS)
