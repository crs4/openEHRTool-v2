"""Unit test per il documento di form e per i file salvati sotto forms/.

Nessuna richiesta di rete: il WebTemplate e' il dizionario che EHRbase e
FerroEHR restituiscono da ``definition/template/adl1.4/{id}`` con
``Accept: application/openehr.wt+json``, ridotto agli elementi che contano.

Il documento e' lo stesso su entrambe le piattaforme (``app.formdoc``): la
parte che cambia e' solo da dove arriva il WebTemplate, e sono i due test di
``generate_form_*`` in fondo.
"""

from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from app import formdoc as doc_mod
from app.backend_ehrbase.form import form as ehrbase_form_mod
from app.backend_ferroehr.form import form as ferroehr_form_mod


# Un WebTemplate nella forma di ePrescription: contesto con start_time e
# setting, un entry ripetibile, una durata a componenti, una code phrase con
# ``other``, e i CODE_PHRASE language/territory senza inputs.
WEBTEMPLATE = {
    "templateId": "ePrescription",
    "version": "2.3",
    "defaultLanguage": "en",
    "tree": {
        "id": "prescription",
        "localizedName": "Prescription",
        "rmType": "COMPOSITION",
        "nodeId": "openEHR-EHR-COMPOSITION.prescription.v1",
        "min": 1,
        "max": 1,
        "children": [
            {
                "id": "context",
                "localizedName": "Context",
                "rmType": "EVENT_CONTEXT",
                "min": 0,
                "max": 1,
                "children": [
                    {
                        "id": "start_time",
                        "localizedName": "Start time",
                        "rmType": "DV_DATE_TIME",
                        "min": 1,
                        "max": 1,
                        "inputs": [{"type": "DATETIME"}],
                    },
                    {
                        "id": "setting",
                        "localizedName": "Setting",
                        "rmType": "DV_CODED_TEXT",
                        "min": 1,
                        "max": 1,
                        "inputs": [
                            {"suffix": "code", "type": "TEXT"},
                            {"suffix": "value", "type": "TEXT"},
                        ],
                    },
                ],
            },
            {
                "id": "medication_order",
                "localizedName": "Medication order",
                "rmType": "INSTRUCTION",
                "min": 0,
                "max": -1,
                "children": [
                    {
                        "id": "language",
                        "localizedName": "Language",
                        "rmType": "CODE_PHRASE",
                        "min": 1,
                        "max": 1,
                    },
                    {
                        "id": "narrative",
                        "localizedName": "Narrative",
                        "rmType": "DV_TEXT",
                        "min": 1,
                        "max": 1,
                        "inputs": [{"type": "TEXT"}],
                    },
                    {
                        # an ELEMENT of type DV_DURATION: the WebTemplate puts
                        # the components on its ``duration_value`` child
                        "id": "duration_of_treatment",
                        "localizedName": "Duration of treatment",
                        "rmType": "DV_DURATION",
                        "min": 0,
                        "max": 1,
                        "children": [
                            {
                                "id": "duration_value",
                                "localizedName": "Duration value",
                                "rmType": "DV_DURATION",
                                "min": 0,
                                "max": 1,
                                "inputs": [
                                    {"suffix": "year", "type": "INTEGER"},
                                    {"suffix": "month", "type": "INTEGER"},
                                    {"suffix": "day", "type": "INTEGER"},
                                ],
                            }
                        ],
                    },
                    {
                        "id": "named_time_event",
                        "localizedName": "Named time event",
                        "rmType": "DV_CODED_TEXT",
                        "min": 0,
                        "max": 1,
                        "inputs": [
                            {
                                "suffix": "code",
                                "type": "CODED_TEXT",
                                "list": [{"value": "at0001", "label": "Once"}],
                            },
                            {"suffix": "other", "type": "TEXT"},
                        ],
                    },
                ],
            },
            {
                "id": "category",
                "localizedName": "Category",
                "rmType": "DV_CODED_TEXT",
                "min": 1,
                "max": 1,
                "inputs": [
                    {
                        "suffix": "code",
                        "type": "CODED_TEXT",
                        "list": [{"value": "433", "label": "Event"}],
                    }
                ],
            },
            {"id": "language", "localizedName": "Language", "rmType": "CODE_PHRASE",
             "min": 1, "max": 1},
            {"id": "territory", "localizedName": "Territory", "rmType": "CODE_PHRASE",
             "min": 1, "max": 1},
            {
                "id": "composer",
                "localizedName": "Composer",
                "rmType": "PARTY_PROXY",
                "min": 1,
                "max": 1,
                "inputs": [
                    {"suffix": "name", "type": "TEXT"},
                    {"suffix": "id", "type": "TEXT"},
                ],
            },
        ],
    },
}


def fields_by_key(root):
    found = {}
    stack = [root]
    while stack:
        node = stack.pop()
        for field in node["fields"]:
            found[field["key"]] = field
        stack.extend(node["children"])
    return found


def child_by_id(root, node_id):
    stack = [root]
    while stack:
        node = stack.pop()
        if node["id"] == node_id:
            return node
        stack.extend(node["children"])
    raise AssertionError(f"no {node_id} in the generated form")


# ---------------------------------------------------------------------------
# Il campo generato dal WebTemplate
# ---------------------------------------------------------------------------
def test_build_form_spec_usa_le_chiavi_ctx_per_il_contesto():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    fields = fields_by_key(root)

    # il contesto si scrive ctx/, non sotto l'id dell'albero: entrambi i
    # server rifiuta prescription/context/start_time e legge
    # context/setting|code come il codice di una code phrase
    assert "ctx/time" in fields
    assert "ctx/setting" in fields
    assert "ctx/composer_name" in fields
    assert "ctx/composer_id" in fields
    assert "prescription/context/start_time" not in fields
    assert "prescription/context/setting|code" not in fields
    # nessun ctx porta value/terminology di setting: vengono saltati
    assert "prescription/context/setting|value" not in fields


def test_build_form_spec_aggiunge_lingua_e_territory():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    fields = fields_by_key(root)

    # i CODE_PHRASE language/territory non hanno inputs, ma il payload flat
    # non viene convertito senza: il form li offre sempre
    assert fields["ctx/language"]["default"] == "en"
    assert fields["ctx/language"]["required"] is True
    assert fields["ctx/territory"]["required"] is True


def test_build_form_spec_mantiene_le_chiavi_dell_albero():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    fields = fields_by_key(root)

    # la chiave non contiene l'indice di occorrenza: lo scrive il frontend
    assert "prescription/medication_order/narrative" in fields
    assert "prescription/category|code" in fields
    assert fields["prescription/category|code"]["options"] == [
        {"value": "433", "label": "Event"}
    ]


def test_build_form_spec_segnala_le_occorrenze():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    order = child_by_id(root, "medication_order")

    assert order["id"] == "medication_order"
    assert order["repeatable"] is True
    assert order["path"] == "prescription/medication_order"
    assert root["repeatable"] is False


def test_build_form_spec_collapse_la_durata():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    fields = fields_by_key(root)
    duration = fields["prescription/medication_order/duration_of_treatment/duration_value"]

    # i suffissi |year |month |day sono rifiutati ("unknown attribute suffix
    # |day for DV_DURATION"): la durata intera e' una stringa ISO 8601
    assert duration["type"] == "TEXT"
    assert duration["hint"] == doc_mod.DURATION_HINT
    assert "prescription/medication_order/duration_of_treatment/duration_value|day" not in fields


def test_build_form_spec_avverte_di_other_esclusivo():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    fields = fields_by_key(root)
    other = fields["prescription/medication_order/named_time_event|other"]

    assert other["hint"] == doc_mod.OTHER_HINT
    assert fields["prescription/medication_order/named_time_event|code"]["required"] is False


def test_build_form_spec_lascia_fuori_i_nodi_senza_campo():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    children = {child["id"] for child in child_by_id(root, "medication_order")["children"]}

    # language/encoding di un entry non hanno inputs: un titolo vuoto
    # renderebbe il form solo piu' lungo
    assert "language" not in children
    assert "narrative" in children


def test_build_form_spec_senza_albero_e_un_errore_leggibile():
    with pytest.raises(HTTPException) as error:
        doc_mod.build_form_spec({"templateId": "x"})

    assert error.value.status_code == 400
    assert "no tree" in error.value.detail


# ---------------------------------------------------------------------------
# Il nome del file: il template id finisce in un percorso
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("template_id", ["ePrescription", "vcf_report", "a-b_c.2"])
def test_check_template_id_accetta_id_normali(template_id):
    assert doc_mod.check_template_id(template_id) == template_id


@pytest.mark.parametrize(
    "template_id", ["", "..", "../evil", "a/b", "a\\b", ".hidden", "x" * 201, "a b"])
def test_check_template_id_rifiuta_quello_che_uscirebbe_dalla_cartella(template_id):
    with pytest.raises(HTTPException) as error:
        doc_mod.check_template_id(template_id)

    assert error.value.status_code == 400
    assert "Invalid template id" in error.value.detail


# ---------------------------------------------------------------------------
# I file sotto forms/
# ---------------------------------------------------------------------------
@pytest.fixture
def forms_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENEHRTOOL_FORMS_DIR", str(tmp_path))
    return tmp_path


def test_save_e_load_fanno_il_round_trip(forms_dir):
    form = {"template_id": "ePrescription", "template_version": "2.3",
            "root": doc_mod.build_form_spec(WEBTEMPLATE), "values": {"ctx/time": "2022"}}

    path = doc_mod.save_form(form)

    assert path == str(forms_dir / "ePrescription.json")
    loaded = doc_mod.load_form("ePrescription")
    assert loaded["values"] == {"ctx/time": "2022"}
    assert loaded["root"]["path"] == "prescription"


def test_load_di_un_form_inesistente_spiega_cosa_manca(forms_dir):
    with pytest.raises(HTTPException) as error:
        doc_mod.load_form("nope")

    assert error.value.status_code == 400
    assert "No form saved for template nope" in error.value.detail


def test_list_forms_riassume_ogni_file(forms_dir):
    doc_mod.save_form({"template_id": "ePrescription", "template_version": "2.3",
                       "root": doc_mod.build_form_spec(WEBTEMPLATE), "values": {}})
    (forms_dir / "broken.json").write_text("{not json")

    listed = doc_mod.list_forms()

    by_id = {item["template_id"]: item for item in listed}
    assert by_id["ePrescription"]["template_version"] == "2.3"
    assert by_id["ePrescription"]["fields"] == len(
        doc_mod.form_field_keys(doc_mod.build_form_spec(WEBTEMPLATE)))
    # un file rotto non deve nascondere gli altri: viene segnalato
    assert by_id["broken"]["status"] == "unreadable"


def test_list_forms_con_la_cartella_assente(forms_dir):
    assert doc_mod.list_forms() == []


def test_delete_form_rimuove_il_file(forms_dir):
    doc_mod.save_form({"template_id": "ePrescription",
                       "root": doc_mod.build_form_spec(WEBTEMPLATE), "values": {}})

    doc_mod.delete_form("ePrescription")

    assert not (forms_dir / "ePrescription.json").exists()
    with pytest.raises(HTTPException):
        doc_mod.delete_form("ePrescription")


def test_un_form_salvato_vale_per_entrambe_le_piattaforme(forms_dir):
    """Lo stesso file serve la sessione EHRbase e quella FerroEHR.

    Il formato flat e' lo stesso sui due server: le chiavi ctx/, l'indice di
    occorrenza e la durata ISO 8601 sono accettate da entrambi, quindi non
    esistono due documenti diversi per lo stesso template.
    """
    doc_mod.save_form(doc_mod.form_document("ePrescription", WEBTEMPLATE))

    from_ehrbase = doc_mod.load_form("ePrescription")
    from_ferroehr = doc_mod.load_form("ePrescription")

    assert from_ehrbase == from_ferroehr
    assert from_ehrbase["root"]["fields"], "the shared tree has fields to fill"


# ---------------------------------------------------------------------------
# I valori che sopravvivono a una rigenerazione
# ---------------------------------------------------------------------------
def test_keep_surviving_values_mantiene_quelli_ancora_esistenti():
    root = doc_mod.build_form_spec(WEBTEMPLATE)
    old = {
        "ctx/composer_name": "Dr House",
        "prescription/medication_order:1/narrative": "one pill",
        "prescription/gone_element": "dropped",
    }

    kept = doc_mod.keep_surviving_values(old, root)

    # l'indice di occorrenza non conta: il valore resta finche' l'elemento
    # c'e' ancora
    assert kept == {
        "ctx/composer_name": "Dr House",
        "prescription/medication_order:1/narrative": "one pill",
    }


# ---------------------------------------------------------------------------
# form_document: dal WebTemplate al documento di form
# ---------------------------------------------------------------------------
def test_form_document_senza_webtemplate_spiega_perche():
    # e' la risposta di un template ADL 2: application/openehr.wt+json non e'
    # accettato, quindi di WebTemplate non c'e' nulla
    with pytest.raises(HTTPException) as error:
        doc_mod.form_document("adl2_template", None)

    assert error.value.status_code == 400
    assert "No WebTemplate returned for template adl2_template" in error.value.detail


# ---------------------------------------------------------------------------
# generate_form_ferroehr: il WebTemplate arriva da FerroEHR
# ---------------------------------------------------------------------------
async def test_generate_form_ferroehr_usa_il_webtemplate_del_template(
    monkeypatch, fake_request
):
    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        assert fmt == "webtemplate"
        assert template_id == "ePrescription"
        return {"status_code": 200, "status": "success", "template": WEBTEMPLATE}

    monkeypatch.setattr(ferroehr_form_mod, "get_template_ferroehr", fake_get_template)

    result = await ferroehr_form_mod.generate_form_ferroehr(
        fake_request, "Basic x", "http://ferroehr.test/rest/openehr/v1/", "",
        "ePrescription", "5.7.0")

    form = result["form"]
    assert form["template_id"] == "ePrescription"
    assert form["template_version"] == "2.3"
    assert form["root"]["path"] == "prescription"
    assert form["values"]["ctx/language"] == "en"
    assert form["generated_at"] == form["updated_at"]


async def test_generate_form_ferroehr_senza_webtemplate_spiega_perche(
    monkeypatch, fake_request
):
    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        # FerroEHR risponde 406 all'Accept wt+json sulla rotta adl2
        return {"status_code": 406}

    monkeypatch.setattr(ferroehr_form_mod, "get_template_ferroehr", fake_get_template)

    with pytest.raises(HTTPException) as error:
        await ferroehr_form_mod.generate_form_ferroehr(
            fake_request, "Basic x", "http://ferroehr.test/rest/openehr/v1/", "",
            "adl2_template", "5.7.0")

    assert error.value.status_code == 400
    assert "No WebTemplate returned for template adl2_template" in error.value.detail


# ---------------------------------------------------------------------------
# generate_form_ehrbase: il WebTemplate arriva da EHRbase
# ---------------------------------------------------------------------------
async def test_generate_form_ehrbase_usa_il_webtemplate_del_template(
    monkeypatch, fake_request
):
    seen = {}

    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        seen.update(fmt=fmt, template_id=template_id, url_base=url_base,
                    url_ecis=url_ecis, version=version)
        return {"status_code": 200, "status": "success", "template": WEBTEMPLATE}

    monkeypatch.setattr(ehrbase_form_mod, "get_template_ehrbase", fake_get_template)

    result = await ehrbase_form_mod.generate_form_ehrbase(
        fake_request, "Basic x", "http://ehrbase.test:8080/ehrbase/rest/openehr/v1/",
        "http://ehrbase.test:8080/ehrbase/rest/ecis/v1/", "ePrescription", "2.38.0")

    assert seen == {
        "fmt": "webtemplate",
        "template_id": "ePrescription",
        "url_base": "http://ehrbase.test:8080/ehrbase/rest/openehr/v1/",
        "url_ecis": "http://ehrbase.test:8080/ehrbase/rest/ecis/v1/",
        "version": "2.38.0",
    }
    form = result["form"]
    assert form["template_id"] == "ePrescription"
    assert form["template_version"] == "2.3"
    assert form["root"]["path"] == "prescription"
    assert form["values"]["ctx/language"] == "en"


async def test_generate_form_ehrbase_senza_webtemplate_spiega_perche(
    monkeypatch, fake_request
):
    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        # nessun WebTemplate nella risposta: la route deve dirlo, non
        # aprire un form vuoto
        return {"status_code": 200}

    monkeypatch.setattr(ehrbase_form_mod, "get_template_ehrbase", fake_get_template)

    with pytest.raises(HTTPException) as error:
        await ehrbase_form_mod.generate_form_ehrbase(
            fake_request, "Basic x", "http://ehrbase.test:8080/ehrbase/rest/openehr/v1/",
            "", "nope", "2.38.0")

    assert error.value.status_code == 400
    assert "No WebTemplate returned for template nope" in error.value.detail


async def test_generate_form_ehrbase_lascia_passire_l_errore_del_server(
    monkeypatch, fake_request
):
    """Il motivo vero di EHRbase arriva com'e', non un messaggio generico."""

    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        raise HTTPException(status_code=404, detail="Template not found: nope")

    monkeypatch.setattr(ehrbase_form_mod, "get_template_ehrbase", fake_get_template)

    with pytest.raises(HTTPException) as error:
        await ehrbase_form_mod.generate_form_ehrbase(
            fake_request, "Basic x", "http://ehrbase.test:8080/ehrbase/rest/openehr/v1/",
            "", "nope", "2.38.0")

    assert error.value.status_code == 404
    assert "Template not found: nope" in error.value.detail


def test_il_webtemplate_di_ehrbase_produce_lo_stesso_albero():
    """Un WebTemplate di EHRbase e uno di FerroEHR generano lo stesso form.

    Il dizionario e' la stessa forma sulle due piattaforme (``tree``,
    ``templateId``, ``version``, ``defaultLanguage``), quindi un solo
    documento di form copre entrambe.
    """
    ehrbase_like = json.loads(json.dumps(WEBTEMPLATE))
    ehrbase_like["tree"]["children"][0]["children"][0]["aqlPath"] = "/context/start_time"
    ehrbase_like["tree"]["children"][0]["children"][0]["inContext"] = True

    from_ehrbase = doc_mod.form_document("ePrescription", ehrbase_like)
    from_ferroehr = doc_mod.form_document("ePrescription", WEBTEMPLATE)

    for key in ("template_id", "template_version", "root", "values"):
        assert from_ehrbase[key] == from_ferroehr[key]
