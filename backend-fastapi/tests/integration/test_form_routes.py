"""Integration test per le route dei form.

Un form e' un file dello strumento sotto ``forms/``, generato dal WebTemplate
del template: per questo le route vivono solo su una sessione FerroEHR, e la
generazione ha bisogno del WebTemplate (i template ADL 2 non ce l'hanno).
"""

from __future__ import annotations

import json

import pytest

from app.backend_ferroehr.form import form as form_backend
from app.routes.form import form as form_route
from tests.integration.support import log_lines

WEBTEMPLATE = {
    "templateId": "ePrescription",
    "version": "2.3",
    "defaultLanguage": "en",
    "tree": {
        "id": "prescription",
        "localizedName": "Prescription",
        "rmType": "COMPOSITION",
        "min": 1,
        "max": 1,
        "children": [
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
            {
                "id": "composer",
                "localizedName": "Composer",
                "rmType": "PARTY_PROXY",
                "min": 1,
                "max": 1,
                "inputs": [{"suffix": "name", "type": "TEXT"}],
            },
        ],
    },
}


@pytest.fixture
def forms_dir(tmp_path, monkeypatch):
    """Cartella dei form isolata: i test non scrivono in backend-fastapi/forms."""
    monkeypatch.setenv("OPENEHRTOOL_FORMS_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def webtemplate(monkeypatch):
    """Il WebTemplate che FerroEHR serve per il template."""

    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        if template_id == "adl2_only":
            return {"status_code": 406}
        assert fmt == "webtemplate"
        return {"status_code": 200, "status": "success", "template": WEBTEMPLATE}

    monkeypatch.setattr(form_backend, "get_template_ferroehr", fake_get_template)


def test_post_form_genera_e_salva_il_file(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    response = client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    form = response.json()["form"]
    assert form["template_id"] == "ePrescription"
    assert form["root"]["path"] == "prescription"
    assert form["values"]["ctx/language"] == "en"
    saved = json.loads((forms_dir / "ePrescription.json").read_text())
    assert saved["template_version"] == "2.3"
    assert any("Create form: form ePrescription generated and saved" in line
             for line in log_lines(fake_redis))


def test_post_form_di_un_template_adl2_spiega_il_motivo(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    response = client.post("/form/?templateid=adl2_only", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "No WebTemplate returned for template adl2_only" in response.json()["form"]["detail"]
    assert not (forms_dir / "adl2_only.json").exists()


def test_post_form_su_sessione_ehrbase_e_rifiutato(
    client, auth_headers, fake_redis, forms_dir, webtemplate
):
    response = client.post("/form/?templateid=ePrescription", headers=auth_headers)

    assert response.status_code == 400
    assert "FerroEHR" in response.json()["form"]["detail"]
    assert list(forms_dir.iterdir()) == []


def test_get_forms_elenco_i_form_salvati(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    response = client.get("/form/forms", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    forms = response.json()["form"]["forms"]
    assert [item["template_id"] for item in forms] == ["ePrescription"]
    assert forms[0]["template_version"] == "2.3"


def test_get_forms_su_sessione_ehrbase_e_rifiutato(client, auth_headers, fake_redis):
    response = client.get("/form/forms", headers=auth_headers)

    assert response.status_code == 400
    assert "FerroEHR" in response.json()["form"]["detail"]


def test_get_form_riporta_il_file_salvato(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    client.put("/form/values/?templateid=ePrescription", json={"values": {"ctx/time": "x"}},
               headers=ferroehr_auth_headers)

    response = client.get("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json()["form"]["values"] == {"ctx/time": "x"}


def test_get_form_inesistente_e_un_400_leggibile(
    client, ferroehr_auth_headers, fake_redis, forms_dir
):
    response = client.get("/form/?templateid=nope", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "No form saved for template nope" in response.json()["form"]["detail"]


def test_put_form_rigenera_e_mantiene_i_valori_ancora_validi(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    client.put(
        "/form/values/?templateid=ePrescription",
        json={"values": {"ctx/composer_name": "Dr House", "prescription/gone": "x"}},
        headers=ferroehr_auth_headers,
    )

    response = client.put("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    form = response.json()["form"]
    # il campo non c'era nel WebTemplate rigenerato: il suo valore cade
    assert form["values"] == {"ctx/composer_name": "Dr House"}
    assert any("Update form: form ePrescription regenerated" in line
             for line in log_lines(fake_redis))


def test_put_form_values_salva_solo_i_valori(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    generated = client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    root = generated.json()["form"]["root"]

    response = client.put(
        "/form/values/?templateid=ePrescription",
        json={"values": {"prescription/category|code": "433"}},
        headers=ferroehr_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["form"]["values"] == 1
    saved = json.loads((forms_dir / "ePrescription.json").read_text())
    assert saved["values"] == {"prescription/category|code": "433"}
    assert saved["root"] == root


def test_delete_form_rimuove_il_file(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    response = client.delete("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert not (forms_dir / "ePrescription.json").exists()
    assert any("Delete form: form ePrescription deleted" in line
             for line in log_lines(fake_redis))


@pytest.mark.parametrize("templateid", ["..", "../evil", "a/b"])
def test_un_template_id_che_sarebbe_un_percorso_e_rifiutato(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate, templateid
):
    response = client.get(f"/form/?templateid={templateid}", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "Invalid template id" in response.json()["form"]["detail"]


@pytest.mark.parametrize("templateid", ["..", "../evil", "a/b"])
def test_generare_un_form_non_chiede_il_webtemplate_di_un_id_sospetto(
    client, ferroehr_auth_headers, fake_redis, forms_dir, monkeypatch, templateid
):
    """La generazione si ferma prima di raggiungere il server."""

    async def fail(*args, **kwargs):  # pragma: no cover - la route non deve arrivarci
        raise AssertionError("the platform must not be asked for this id")

    monkeypatch.setattr(form_route, "generate_form_ferroehr", fail)

    response = client.post(f"/form/?templateid={templateid}", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "Invalid template id" in response.json()["form"]["detail"]
    assert list(forms_dir.iterdir()) == []
