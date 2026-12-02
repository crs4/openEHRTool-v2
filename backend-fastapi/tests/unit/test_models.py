"""Unit test per i modelli Pydantic e le enum in app/models."""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.models import VersionedObjectId, formatEnum
from app.models.auth.login import LoginRequest
from app.models.composition.composition import get_composition_enum_value
from app.models.contribution.contribution import get_contribution_enum_value
from app.models.ehr.ehr import get_ehr_enum_value
from app.models.demographic.demographic import (
    check_party_id,
    get_party_type_enum_value,
)
from app.models.query.query import (
    AQLName,
    AQLVersion,
    check_cohort_body,
    check_query_name,
    check_query_name_ferroehr,
)
from app.models.template.template import get_adl_enum_value, get_template_enum_value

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


def test_composition_enum_value_none_restituisce_400():
    # Le route composition dichiarano format opzionale (Query(None)):
    # senza format il validatore deve rispondere 400, non crashare con 500.
    with pytest.raises(HTTPException) as exc:
        get_composition_enum_value(None)
    assert exc.value.status_code == 400
    assert "Invalid composition enum value" in exc.value.detail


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


def test_login_request_platform_di_default_e_ehrbase():
    request = LoginRequest(
        username="u", password="p", url="http://ehrbase:8080/ehrbase/"
    )
    assert request.platform == "ehrbase"


@pytest.mark.parametrize(
    ("value", "expected"),
    [("ehrbase", "ehrbase"), ("ferroehr", "ferroehr"), (" FerroEHR ", "ferroehr")],
)
def test_login_request_platform_accetta_le_piattaforme_note(value, expected):
    request = LoginRequest(
        username="u", password="p", url="http://x:8080/x/", platform=value
    )
    assert request.platform == expected


def test_login_request_platform_sconosciuta_e_rifiutata():
    with pytest.raises(ValidationError):
        LoginRequest(
            username="u",
            password="p",
            url="http://x:8080/x/",
            platform="not-a-platform",
        )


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


# ---------------------------------------------------------------------------
# nomi di stored query: FerroEHR segue la grammatica ITS-REST, EHRbase no
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "value",
    [
        "query2",
        "query",
        "my_query",
        "query-2",
        "query.2",
        "Query2",
        "org.example::query2",
        "org.ehrbase.local::myquery",
    ],
)
def test_check_query_name_ferroehr_accetta(value):
    """Un nome semplice è registrabile su FerroEHR: il tool non deve fermarlo."""
    assert check_query_name_ferroehr(value) is None


@pytest.mark.parametrize("value", ["", "query 2", "query#2", "qür", "a::b::c", "::q"])
def test_check_query_name_ferroehr_rifiuta(value):
    with pytest.raises(HTTPException) as exc:
        check_query_name_ferroehr(value)
    assert exc.value.status_code == 400
    assert "characters" in exc.value.detail or "empty" in exc.value.detail


@pytest.mark.parametrize("value", ["aql", "AQL", "org.x::aql"])
def test_check_query_name_ferroehr_aql_riservata(value):
    with pytest.raises(HTTPException) as exc:
        check_query_name_ferroehr(value)
    assert exc.value.status_code == 400
    assert "reserved" in exc.value.detail


def test_check_query_name_su_ferroehr_lascia_passare_query2():
    """Il caso segnalato: 'query2' dava 400 dal tool, 200 dal server."""
    assert check_query_name("query2", ferroehr=True) is None


def test_check_query_name_su_ehrbase_vuole_ancora_il_namespace():
    with pytest.raises(HTTPException) as exc:
        check_query_name("query2", ferroehr=False)
    assert exc.value.status_code == 400
    assert "org.ehrbase.local::myquery" in exc.value.detail
    assert check_query_name("org.ehrbase.local::myquery", ferroehr=False) is None


# ---------------------------------------------------------------------------
# corpo della cohort query FerroEHR: AQL + cohort, non una AQL e basta
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "body",
    [
        '{"q": "SELECT c/uid/value FROM EHR e CONTAINS COMPOSITION c",'
        ' "cohort": [{"name": "city", "value": "Groningen"}]}',
        '{"q": "SELECT c FROM EHR e CONTAINS CLUSTER c","cohort":['
        '{"name":"age_band","value":"40-49"},{"name":"sex","value":"female"}],'
        '"purpose":"secondary-use","fetch":100,"offset":10}',
        '{"q": "SELECT c FROM EHR e CONTAINS COMPOSITION c",'
        ' "subjects": [{"id": "1793131381", "namespace": "benchmark"}]}',
    ],
)
def test_check_cohort_body_accetta(body):
    """Un body che FerroEHR eseguirebbe non deve essere fermato dal tool."""
    assert json.loads(check_cohort_body(body))["q"]


@pytest.mark.parametrize(
    "body,reason",
    [
        # il caso segnalato: una AQL senza cohort non è una cohort query
        ('{"q": "SELECT c from EHR e CONTAINS COMPOSITION c"}', "needs a cohort"),
        ("{not json", "not valid JSON"),
        ('[]', "must be an object"),
        ('{"cohort": [{"name": "city", "value": "x"}]}', "'q'"),
        ('{"q": "   ", "cohort": [{"name": "city", "value": "x"}]}', "'q'"),
        (
            '{"q": "SELECT c FROM EHR e", "ehr_id": '
            '"123e4567-e89b-12d3-a456-426614174000",'
            ' "cohort": [{"name": "city", "value": "x"}]}',
            "ehr_id",
        ),
        (
            '{"q": "SELECT c FROM EHR e","cohort":[{"name":"eye_color","value":"blue"}]}',
            "Unknown cohort predicate",
        ),
        ('{"q": "SELECT c FROM EHR e","cohort":[{"name":"city"}]}', "'name' and"),
        ('{"q": "SELECT c FROM EHR e","cohort":"city=Groningen"}', "needs a cohort"),
        ('{"q": "SELECT c FROM EHR e","subjects":[{"id":"1"}]}', "'id' and"),
    ],
)
def test_check_cohort_body_spiega_cosa_manca(body, reason):
    with pytest.raises(HTTPException) as exc:
        check_cohort_body(body)
    assert exc.value.status_code == 400
    assert reason in exc.value.detail


def test_check_cohort_body_riserializza_il_body():
    """Il body viaggia normalizzato: il server riceve JSON valido."""
    sent = check_cohort_body(
        '{"q":"SELECT c FROM EHR e","cohort":[{"name":"city","value":"Groningen"}]}'
    )
    assert json.loads(sent) == {
        "q": "SELECT c FROM EHR e",
        "cohort": [{"name": "city", "value": "Groningen"}],
    }


# ---------------------------------------------------------------------------
# generazione ADL: la sceglie l'utente, il tool non la deduce mai
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "value,expected",
    [("adl1.4", "adl1.4"), ("ADL2", "adl2"), (" adl2 ", "adl2")],
)
def test_adl_enum_valida(value, expected):
    assert get_adl_enum_value(value) == expected


@pytest.mark.parametrize("value", ["", "adl3", "1.4", "xml"])
def test_adl_enum_invalida(value):
    with pytest.raises(HTTPException) as exc:
        get_adl_enum_value(value)
    assert exc.value.status_code == 400


def test_template_enum_ammette_le_rappresentanze_adl2():
    assert get_template_enum_value("adl2source") == "adl2source"
    assert get_template_enum_value("ADL2OPTJSON") == "adl2optjson"


# ---------------------------------------------------------------------------
# tipo di party demografico: lo sceglie l'utente, validazione esplicita
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "value,expected",
    [("person", "person"), ("Organisation", "organisation"), (" role ", "role"),
     ("group", "group"), ("agent", "agent")],
)
def test_party_type_valido(value, expected):
    assert get_party_type_enum_value(value) == expected


@pytest.mark.parametrize("value", ["", "party", "patient", "ehr"])
def test_party_type_invalido(value):
    with pytest.raises(HTTPException) as exc:
        get_party_type_enum_value(value)
    assert exc.value.status_code == 400


@pytest.mark.parametrize(
    "value",
    [
        "123e4567-e89b-12d3-a456-426614174000",
        # the form FerroEHR hands back after a create, and the form the user
        # copies into the next method: a versioned id, not a bare UUID
        "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1",
        " 01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1 ",
    ],
)
def test_party_id_accetta_uuid_e_id_versionato(value):
    assert check_party_id(value) == value.strip()


@pytest.mark.parametrize(
    "value",
    ["", "party-1", "01a23798-f653-71f2-a368-83887e1630b3::", "1::2::3",
     "01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local"],
)
def test_party_id_invalido_spiega_la_forma(value):
    with pytest.raises(HTTPException) as exc:
        check_party_id(value)
    assert exc.value.status_code == 400
    assert "UUID::name::1" in exc.value.detail
