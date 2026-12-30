import json

import pytest

from agentsphere_cli.errors import CliError, EXIT_ERROR, EXIT_INVALID_CONFIG
from agentsphere_cli.output import build_envelope, emit_json, query_json


def test_build_envelope():
    env = build_envelope("agentsphere sandbox create", {"sandboxID": "sbx-1"})
    assert env["Meta"]["Command"] == "agentsphere sandbox create"
    assert env["Meta"]["Channel"] == "stable"
    assert env["Warnings"] == []
    assert env["Data"] == {"sandboxID": "sbx-1"}


def test_query_json_nested_key():
    data = {"Data": {"sandboxID": "sbx-123", "metadata": {"name": "demo"}}}
    assert query_json(data, ".Data.sandboxID") == "sbx-123"
    assert query_json(data, ".Data.metadata.name") == "demo"


def test_query_json_index():
    data = {"Data": {"items": [{"id": "a"}, {"id": "b"}]}}
    assert query_json(data, ".Data.items[0].id") == "a"
    assert query_json(data, ".Data.items[1].id") == "b"


def test_query_json_none_returns_data():
    data = {"Data": 1}
    assert query_json(data, None) is data
    assert query_json(data, "") is data


def test_query_json_missing_value():
    with pytest.raises(CliError) as e:
        query_json({"Data": {}}, ".Data.sandboxID")
    assert e.value.exit_code == EXIT_ERROR


def test_query_json_unsupported_expr():
    with pytest.raises(CliError) as e:
        query_json({"Data": {}}, ".Data[]")
    assert e.value.exit_code == EXIT_INVALID_CONFIG


def test_query_json_type_mismatch():
    with pytest.raises(CliError) as e:
        query_json({"Data": "str"}, ".Data.sandboxID")
    assert e.value.exit_code == EXIT_ERROR


def test_emit_json_jq_string_prints_raw(capsys):
    envelope = build_envelope("cmd", {"sandboxID": "sbx-123"})
    emit_json(envelope, ".Data.sandboxID")
    assert capsys.readouterr().out.strip() == "sbx-123"


def test_emit_json_without_jq_prints_json(capsys):
    envelope = build_envelope("cmd", {"Data": {"sandboxID": "sbx-123"}})
    emit_json(envelope)
    out = capsys.readouterr().out
    assert json.loads(out) == envelope


def test_emit_json_jq_number_prints_json(capsys):
    envelope = build_envelope("cmd", {"n": 42})
    emit_json(envelope, ".Data.n")
    assert capsys.readouterr().out.strip() == "42"
