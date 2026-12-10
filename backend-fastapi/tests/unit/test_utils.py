"""Unit test per app/utils.py (funzioni pure e filtri)."""

from __future__ import annotations

import base64
import json
import re

import pytest
from fastapi import HTTPException

from app import utils
from app.utils import (
    EHRBaseVersion,
    analyze_comparison_json,
    analyze_comparison_xml,
    change_dict_naming_convention,
    change_naming,
    compareEhrbaseVersions,
    compare_jsons,
    compare_xmls,
    composition_check,
    is_ferroehr,
    select_backend,
    setFerroEHRpaths,
    template_ids,
    convert_duration_to_days,
    convertcase,
    duration_to_days,
    evaluate_custom_search,
    filter_customsearch,
    filter_methods,
    filter_order,
    filter_outcome,
    filter_type,
    findexprandtokens,
    flatten,
    getauth,
    get_exception_status_code,
    get_url_base_tags,
    insertlogline,
    is_input_safe,
    parse_search_expression,
    setEHRbasepaths,
)

LOG_TS = "2024/01/01-10:00:00-"


# ---------------------------------------------------------------------------
# helper di base
# ---------------------------------------------------------------------------
def test_getauth_costruisce_basic_base64():
    expected = base64.b64encode(b"user:pass").decode("ascii")
    assert getauth("user", "pass") == "Basic " + expected


def test_setEHRbasepaths_restituisce_i_sei_prefissi():
    assert setEHRbasepaths("http://ehrbase:8080/ehrbase/") == (
        "http://ehrbase:8080/ehrbase/rest/openehr/v1/",
        "http://ehrbase:8080/ehrbase/rest/ecis/v1/",
        "http://ehrbase:8080/ehrbase/rest/admin/",
        "http://ehrbase:8080/ehrbase/management/",
        "http://ehrbase:8080/ehrbase/rest/status",
        "http://ehrbase:8080/ehrbase/rest/experimental/tags/",
    )


def test_get_url_base_tags_usa_la_sessione_quando_c_e():
    session = {
        "url_base": "http://ehrbase:8080/ehrbase/rest/openehr/v1/",
        "url_base_tags": "http://ehrbase:8080/ehrbase/rest/experimental/tags/",
    }
    assert get_url_base_tags(session) == (
        "http://ehrbase:8080/ehrbase/rest/experimental/tags/"
    )


def test_get_url_base_tags_deriva_da_url_base_nelle_sessioni_vecchie():
    session = {"url_base": "http://ehrbase:8080/ehrbase/rest/openehr/v1/"}
    assert get_url_base_tags(session) == (
        "http://ehrbase:8080/ehrbase/rest/experimental/tags/"
    )


def test_setFerroEHRpaths_restituisce_i_sei_prefissi():
    assert setFerroEHRpaths("http://ferroehr:8080/ferroehr/") == (
        "http://ferroehr:8080/ferroehr/rest/openehr/v1/",
        "",
        "http://ferroehr:8080/ferroehr/rest/openehr/v1/admin/",
        "http://ferroehr:8080/ferroehr/rest/extensions/v1/admin/",
        "http://ferroehr:8080/ferroehr/rest/status",
        "http://ferroehr:8080/ferroehr/rest/extensions/v1/",
    )


def test_setFerroEHRpaths_aggiunge_lo_slash_finale():
    assert setFerroEHRpaths("http://ferroehr:8080/ferroehr")[0] == (
        "http://ferroehr:8080/ferroehr/rest/openehr/v1/"
    )


# ---------------------------------------------------------------------------
# selezione del backend in base alla piattaforma di sessione
# ---------------------------------------------------------------------------
def test_is_ferroehr_vero_solo_per_sessioni_ferroehr():
    assert is_ferroehr({"platform": "ferroehr"}) is True
    assert is_ferroehr({"platform": "ehrbase"}) is False
    # le sessioni create prima della multi-piattaforma non hanno platform
    assert is_ferroehr({}) is False
    assert is_ferroehr(None) is False


def test_select_backend_sceglie_la_funzione_giusta():
    def ehrbase_fn():
        return "ehrbase"

    def ferroehr_fn():
        return "ferroehr"

    chosen = select_backend({"platform": "ferroehr"}, ehrbase_fn, ferroehr_fn)
    assert chosen() == "ferroehr"
    chosen = select_backend({"platform": "ehrbase"}, ehrbase_fn, ferroehr_fn)
    assert chosen() == "ehrbase"
    chosen = select_backend({}, ehrbase_fn, ferroehr_fn)
    assert chosen() == "ehrbase"


def test_template_ids_legge_le_due_ortografie_dei_template():
    # EHRbase risponde template_id, FerroEHR templateId: un check non puo'
    # chiamare assente un template solo perche' la chiave e' scritta diversa
    assert template_ids([{"template_id": "a", "concept": "a"}]) == {"a"}
    assert template_ids([{"templateId": "b"}]) == {"b"}
    assert template_ids({"templates": [{"template_id": "c"}]}) == {"c"}
    assert template_ids({"template": ["d"]}) == {"d"}
    assert template_ids([]) == set()
    assert template_ids(None) == set()


# ---------------------------------------------------------------------------
# normalizzazione e flatten
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("someKey", "some_key"),
        ("SomeKey", "some_key"),
        ("already_snake", "already_snake"),
        ("compositionUid", "composition_uid"),
    ],
)
def test_convertcase(value, expected):
    assert convertcase(value) == expected


def test_flatten_annida_le_chiavi_e_tratta_le_liste_come_foglie():
    assert flatten({"a": {"b": 1}, "c": [1, 2]}) == {"a_b": 1, "c": [1, 2]}


def test_flatten_dizionario_vuoto():
    assert flatten({}) == {}


def test_change_dict_naming_convention_ricorsivo_su_dict_e_liste():
    source = {"someKey": {"anotherKey": 1}, "listKey": [{"innerKey": 2}]}
    assert change_dict_naming_convention(source, convertcase) == {
        "some_key": {"another_key": 1},
        "list_key": [{"inner_key": 2}],
    }


def test_change_dict_naming_convention_lascia_passare_i_non_dict():
    assert change_dict_naming_convention(42, convertcase) == 42


def test_change_naming_applica_convertcase():
    assert change_naming({"someKey": 1}) == {"some_key": 1}


# ---------------------------------------------------------------------------
# durate e analisi difference
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("value", "expected"),
    [("P1D", 1), ("P2W", 14), ("P1Y", 365), ("P1M", -1)],
)
def test_convert_duration_to_days(value, expected):
    assert convert_duration_to_days(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("P7D", 7),
        ("P1W", 7),
        ("P2Y", 730),
        ("P1M", None),
        ("P1.5D", None),
        ("PT1H", None),
        ("P", None),
        ("", None),
        (None, None),
    ],
)
def test_duration_to_days_restituisce_none_per_valori_non_supportati(value, expected):
    assert duration_to_days(value) == expected


def test_analyze_comparison_json_add_remove_replace():
    differences = [
        {"add": "/a", "value": 1},
        {"remove": "/b", "value": 2},
        {"replace": "/c", "value": "x", "prev": "y"},
    ]
    assert analyze_comparison_json(differences) == 3


def test_analyze_comparison_json_ignora_uid():
    assert analyze_comparison_json([{"add": "/_uid", "value": "x"}]) == 0


def test_analyze_comparison_json_ignora_timestamp_con_stesso_prefisso():
    differences = [
        {
            "replace": "/time",
            "value": "2020-01-01T10:00:00.000Z",
            "prev": "2020-01-01T10:00:00.000+01:00",
        }
    ]
    assert analyze_comparison_json(differences) == 0


def test_analyze_comparison_json_converte_durate_equivalenti():
    # Le durate vanno confrontate convertendo l'unita' in giorni.
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P7D", "prev": "P1W"}]
        )
        == 0
    )
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P1Y", "prev": "P365D"}]
        )
        == 0
    )
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P1D", "prev": "P1W"}]
        )
        == 1
    )
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P2D", "prev": "P1W"}]
        )
        == 1
    )


def test_analyze_comparison_json_durate_con_unita_non_supportata_conta():
    # Mesi e anni non convertibili con certezza: vanno segnalati come differenza.
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P1M", "prev": "P2M"}]
        )
        == 1
    )


def test_analyze_comparison_json_durata_non_valida_non_solleva():
    assert (
        analyze_comparison_json(
            [{"replace": "/duration", "value": "P1.5D", "prev": "P1D"}]
        )
        == 1
    )


def test_analyze_comparison_json_replace_generico_conta():
    assert (
        analyze_comparison_json(
            [{"replace": "/x", "value": "nuovo", "prev": "vecchio"}]
        )
        == 1
    )


def test_analyze_comparison_xml_ignora_uid_e_durate_equivalenti():
    results = [
        ["@@ hunk #1:", '-<uid xsi:type="OBJECT_VERSION_ID">x</uid>', "+<uid>x</uid>"],
        ["@@ hunk #2:", "-<value>P7D</value>", "+<value>P1W</value>"],
        ["@@ hunk #3:", "-<value>P1D</value>", "+<value>P2D</value>"],
    ]
    assert analyze_comparison_xml(results) == 1


def test_analyze_comparison_xml_salta_le_righe_senza_hunk():
    assert analyze_comparison_xml([["riga", "<value>P1D</value>"]]) == 0


def test_analyze_comparison_xml_ignora_hunk_vuoti_o_incompleti():
    assert analyze_comparison_xml([[], ["@@ hunk #1:"]]) == 0


def test_composition_check_senza_differenze_restituisce_none(monkeypatch):
    monkeypatch.setattr(utils, "compare_compositions", lambda *a, **k: [])
    assert composition_check("{}", "{}", "json") is None


def test_composition_check_con_differenze_restituisce_il_confronto(monkeypatch):
    comparison = [{"add": "/a", "value": 1}]
    monkeypatch.setattr(utils, "compare_compositions", lambda *a, **k: comparison)
    assert composition_check("{}", "{}", "json") == comparison


def test_compare_jsons_identici_restituisce_lista_vuota():
    assert json.loads(compare_jsons('{"a": {"b": 1}}', '{"a": {"b": 1}}')) == []


def test_compare_jsons_diversi_restituisce_differenze():
    result = json.loads(compare_jsons('{"a": 1}', '{"a": 2}'))
    assert isinstance(result, list)
    assert result


def test_compare_xmls_identici_restituisce_un_hunk_vuoto():
    # Comportamento attuale di xdiff: documento identico -> [[]].
    # analyze_comparison_xml ignora gli hunk vuoti.
    assert compare_xmls("<root><v>1</v></root>", "<root><v>1</v></root>") == [[]]


def test_composition_check_xml_identici_restituisce_none():
    assert composition_check(
        "<root><v>1</v></root>", "<root><v>1</v></root>", "xml"
    ) is None


def test_compare_xmls_diversi_produce_almeno_un_hunk():
    result = compare_xmls("<root><v>1</v></root>", "<root><v>2</v></root>")
    assert any(line.startswith("@@ hunk") for hunk in result for line in hunk)


# ---------------------------------------------------------------------------
# filtri log
# ---------------------------------------------------------------------------
def test_filter_methods_all_restituisce_tutto():
    values = [LOG_TS + "Get EHR: ehr retrieved"]
    assert filter_methods(values, "All") == values


def test_filter_methods_seleziona_per_sottostringa_del_metodo():
    values = [
        LOG_TS + "Get EHR: ehr retrieved",
        LOG_TS + "Get templates: templates retrieved",
    ]
    assert filter_methods(values, "templates") == [values[1]]


def test_filter_type_case_insensitive():
    values = [LOG_TS + "Get EHR: ehr retrieved", LOG_TS + "Post template: ok"]
    assert filter_type(values, "ehr") == [values[0]]
    assert filter_type(values, "TEMPLATE") == [values[1]]


def test_filter_outcome_success_e_failure():
    values = [
        LOG_TS + "Get templates: templates retrieved successfully",
        LOG_TS + "Get templates: templates could not be retrieved",
        LOG_TS + "Get query: query could not be retrieved",
        LOG_TS + "Get EHR by ehrid: ehr could not be retrieved",
    ]
    assert filter_outcome(values, "Success") == [values[0]]
    assert filter_outcome(values, "Failure") == values[1:]


def test_filter_outcome_logged_in():
    values = [
        LOG_TS + "Successfully logged in with username: u",
        LOG_TS + "Unsuccessfully logged in with username: u",
    ]
    assert filter_outcome(values, "Success") == [values[0]]
    assert filter_outcome(values, "Failure") == [values[1]]


def test_filter_outcome_all_restituisce_tutto():
    values = [LOG_TS + "Get EHR: ok"]
    assert filter_outcome(values, "All") == values


def test_filter_order_oldest_e_newest():
    oldest = "2024/01/01-09:00:00-primo"
    newest = "2024/01/02-09:00:00-secondo"
    assert filter_order([newest, oldest], "oldest") == [oldest, newest]
    assert filter_order([oldest, newest], "newest") == [newest, oldest]


def test_filter_order_formato_invalido_solleva_valueerror():
    with pytest.raises(ValueError):
        filter_order(["non-un-timestamp"], "oldest")


def test_filter_order_valore_sconosciuto_solleva_400():
    with pytest.raises(HTTPException) as exc:
        filter_order([], "recentissimo")
    assert exc.value.status_code == 400


def test_filter_outcome_valore_sconosciuto_solleva_400():
    with pytest.raises(HTTPException) as exc:
        filter_outcome([], "recentissimo")
    assert exc.value.status_code == 400


def test_filter_outcome_ammette_maiuscole_minuscole():
    values = [
        LOG_TS + "Post composition: composition ok",
        LOG_TS + "Post composition: composition could not be posted",
    ]
    assert filter_outcome(values, "success") == [values[0]]
    assert filter_outcome(values, "FAILURE") == [values[1]]


def test_filtri_log_non_crollano_su_righe_malformate():
    values = ["rigasenzacolon", LOG_TS + "Get EHR: ok"]
    assert filter_methods(values, "Get") == [values[1]]
    assert filter_type(values, "ehr") == [values[1]]


def test_compare_ehrbase_versions_padda_con_zeri():
    # "2.5.0.1" deve risultare > "2.5.0", non uguale
    assert compareEhrbaseVersions("2.5.0.1", "2.5.0") == 1
    assert compareEhrbaseVersions("2.5.0", "2.5.0.1") == 0
    assert compareEhrbaseVersions("2.5", "2.5.0") == 0


# ---------------------------------------------------------------------------
# status code delle eccezioni
# ---------------------------------------------------------------------------
def test_get_exception_status_code_da_http_exception():
    assert get_exception_status_code(HTTPException(status_code=404)) == 404


def test_get_exception_status_code_eccezione_generica_usa_il_default():
    assert get_exception_status_code(RuntimeError("boom")) == 500
    assert get_exception_status_code(RuntimeError("boom"), default=503) == 503


def test_get_exception_status_code_status_non_valido_usa_il_default():
    class Strana(Exception):
        status_code = "non-un-numero"

    assert get_exception_status_code(Strana()) == 500


# ---------------------------------------------------------------------------
# custom search
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("testo normale", True),
        ("os.system('ls')", False),
        ("__import__", False),
        ("eval(1)", False),
        ("exec (1)", False),
        ("open (file)", False),
    ],
)
def test_is_input_safe(value, expected):
    assert is_input_safe(value) is expected


def test_findexprandtokens_traduce_operatori_e_estrae_token():
    expression, tokens = findexprandtokens("foo AND bar OR baz")
    assert tokens == {"foo", "bar", "baz"}
    assert "and" in expression
    assert "or" in expression
    assert "AND" not in expression


def test_parse_search_expression_costruisce_l_albero():
    node = parse_search_expression("foo AND bar OR baz")
    assert node[0] == "or"
    assert node[1] == ("and", ("term", "foo"), ("term", "bar"))
    assert node[2] == ("term", "baz")


def test_parse_search_espressione_non_valida_solleva_valueerror():
    with pytest.raises(ValueError):
        parse_search_expression("foo AND")
    with pytest.raises(ValueError):
        parse_search_expression("(foo bar")
    with pytest.raises(ValueError):
        parse_search_expression("AND foo")


def test_evaluate_custom_search_token_semplice():
    node = parse_search_expression("foo")
    assert evaluate_custom_search(node, "valore con foo") is True
    assert evaluate_custom_search(node, "valore con bar") is False


def test_evaluate_custom_search_con_and_or_not():
    node = parse_search_expression("foo AND NOT bar")
    assert evaluate_custom_search(node, "foo") is True
    assert evaluate_custom_search(node, "foo bar") is False

    node = parse_search_expression("foo OR bar")
    assert evaluate_custom_search(node, "solo bar") is True


def test_evaluate_custom_search_parentesi():
    node = parse_search_expression("(foo OR bar) AND baz")
    assert evaluate_custom_search(node, "bar baz") is True
    assert evaluate_custom_search(node, "bar qux") is False


@pytest.mark.parametrize(
    ("term", "text", "expected"),
    [
        ("*mid*", "xxmidxx", True),
        ("*mid*", "xx", False),
        ("*mid", "xxmid", True),
        ("mid*", "midxx", True),
    ],
)
def test_evaluate_custom_search_wildcard(term, text, expected):
    node = parse_search_expression(term)
    assert evaluate_custom_search(node, text) is expected


def test_filter_customsearch_vuoto_restituisce_tutto():
    values = ["foo", "bar"]
    assert filter_customsearch(values, "") == values


def test_filter_customsearch_espressione_malformata_solleva_400():
    with pytest.raises(HTTPException) as exc:
        filter_customsearch(["foo", "bar"], "foo AND")
    assert exc.value.status_code == 400


def test_filter_customsearch_non_esegue_codice():
    # il vecchio eval permetteva espressioni con parentesi/func: ora sono
    # solo parole da confrontare, e la sintassi non valida risponde 400
    values = ["Get EHR: foo"]
    assert filter_customsearch(values, "getattr") == []
    assert filter_customsearch(values, "foo AND NOT getattr") == values
    with pytest.raises(HTTPException) as exc:
        filter_customsearch(values, "getattr(1,2)")
    assert exc.value.status_code == 400


def test_filter_customsearch_filtra_i_valori_corrispondenti():
    values = ["Get EHR: foo", "Get template: bar"]
    assert filter_customsearch(values, "foo") == [values[0]]


# ---------------------------------------------------------------------------
# redis log
# ---------------------------------------------------------------------------
def test_insertlogline_scrive_timestamp_e_messaggio(fake_redis):
    assert insertlogline(fake_redis, "messaggio") is None
    stored = fake_redis.get_list("log")
    assert len(stored) == 1
    assert stored[0].endswith("messaggio")
    assert re.match(r"^\d{4}/\d{2}/\d{2}-\d{2}:\d{2}:\d{2}-", stored[0])


def test_insertlogline_senza_redis_restituisce_errore():
    assert insertlogline(None, "x") == "error: redis not initialized"


def test_insertlogline_con_redis_che_fallisce_restituisce_tupla(fake_redis):
    fake_redis.fail_rpush = True
    result = insertlogline(fake_redis, "x")
    assert isinstance(result, tuple)
    assert result[0] == "error:"


# ---------------------------------------------------------------------------
# versioni EHRBase
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("running", "specific", "expected"),
    [
        ("latest", "2.5.0", 1),
        ("2.6.0", "2.5.0", 1),
        ("2.4.0", "2.5.0", 0),
        ("3.0.0", "2.5.0", 1),
    ],
)
def test_compareEhrbaseVersions(running, specific, expected):
    assert compareEhrbaseVersions(running, specific) == expected


def test_compareEhrbaseVersions_uguali_restituisce_zero():
    assert compareEhrbaseVersions("2.5.0", "2.5.0") == 0


@pytest.mark.parametrize("running", ["2.5.x", "2.x.0", ""])
def test_compareEhrbaseVersions_invalida_solleva_400(running):
    with pytest.raises(EHRBaseVersion) as exc:
        compareEhrbaseVersions(running, "2.5.0")
    assert exc.value.status_code == 400
    assert "parsing ehrbase version" in exc.value.detail
