"""Unit test per i modelli Pydantic e le enum in app/models."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.models import VersionedObjectId, formatEnum
from app.models.auth.login import LoginRequest
from app.models.composition.composition import get_composition_enum_value
from app.models.contribution.contribution import get_contribution_enum_value
from app.models.ehr.ehr import get_ehr_enum_value
from app.models.query.query import AQLName, AQLVersion
from app.models.template.template import get_template_enum_value

VALID_UID = "123e4567-e89b-12d3-a456-426614174000::local.ehrbase.org::1"


def test_versioned_object_id_valido():
    value = VersionedObjectId(VALID_UID)
    assert str(value) == VALID_UID
    assert value.versionedId == VALID_UID


@pytest.mark.parametrize(
    "value",
    [
        "non-un-uuid::local::1",
        "123e4567-e89b-12d3-a456-426614174000::local::non-un-numero",
        "solo::due-parti",
    ],
)
def test_versioned_object_id_invalido(value):
    with pytest.raises(ValueError):
        VersionedObjectId(value)


def test_format_enum_valori():
    assert {item.value for item in formatEnum} == {"json", "xml", "flat", "structured"}


@pytest.mark.parametrize(
    ("resolver", "input_value", "expected"),
    [
        (get_ehr_enum_value, "JSON", "json"),
        (get_composition_enum_value, "Flat", "flat"),
        (get_template_enum_value, "OPT", "opt"),
        (get_contribution_enum_value, "XML", "xml"),
    ],
)
def test_enum_resolver_case_insensitive(resolver, input_value, expected):
    assert resolver(input_value) == expected


@pytest.mark.parametrize(
    "resolver",
    [
        get_ehr_enum_value,
        get_composition_enum_value,
        get_template_enum_value,
        get_contribution_enum_value,
    ],
)
def test_enum_resolver_valore_invalido(resolver):
    with pytest.raises(HTTPException) as exc:
        resolver("inesistente")
    assert exc.value.status_code == 400


def test_login_request_valido():
    request = LoginRequest(
        username="ehrbase-user",
        password="SuperSecretPassword",
        url="http://ehrbase:8080/ehrbase/",
    )
    assert request.url.host == "ehrbase"


def test_login_request_url_non_valida():
    with pytest.raises(ValidationError):
        LoginRequest(username="u", password="p", url="non-un-url")


def test_aql_version_valida():
    assert AQLVersion(root="1.0.0").root == "1.0.0"


@pytest.mark.parametrize("value", ["1.0", "1.0.0.0", "1.a.0"])
def test_aql_version_invalida(value):
    with pytest.raises(HTTPException) as exc:
        AQLVersion(root=value)
    assert exc.value.status_code == 400


def test_aql_name_valido():
    assert AQLName(name="org.ehrbase.local::myquery").name == (
        "org.ehrbase.local::myquery"
    )


@pytest.mark.parametrize(
    "value",
    ["", "senza-separatore", "org.ehrbase::query", "org.ehrbase.local::my.query"],
)
def test_aql_name_invalido(value):
    with pytest.raises(HTTPException) as exc:
        AQLName(name=value)
    assert exc.value.status_code == 400
