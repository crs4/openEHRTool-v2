"""Integration test per le route dei form.

Un form e' un file dello strumento sotto ``forms/``, generato dal WebTemplate
del template. Le route funzionano su entrambe le piattaforme: solo la
generazione dipende dal server da cui arriva il WebTemplate (i template ADL 2
non ce l'hanno), mentre il documento e i suoi valori sono gli stessi.
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi import HTTPException

from app.backend_ehrbase.form import form as ehrbase_form_backend
from app.backend_ferroehr.form import form as ferroehr_form_backend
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


@pytest.fixture(autouse=True)
def template_on_the_platform(monkeypatch):
    """La piattaforma ha il template: Run e Update lo verificano prima di agire."""

    async def fake_list(request, auth, url_base):
        return {
            "status_code": 200,
            "status": "success",
            "template": [{"template_id": "ePrescription"}],
        }

    monkeypatch.setattr(form_route, "get_templates_ehrbase", fake_list)
    monkeypatch.setattr(form_route, "get_templates_ferroehr", fake_list)


def template_list_gone(monkeypatch, platform):
    """Fa rispondere la piattaforma che di quel template non c'e' nulla."""

    async def fake_list(request, auth, url_base):
        return {"status_code": 200, "status": "success", "template": []}

    monkeypatch.setattr(form_route, f"get_templates_{platform}", fake_list)


@pytest.fixture
def webtemplate(monkeypatch):
    """Il WebTemplate che FerroEHR serve per il template."""

    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        if template_id == "adl2_only":
            return {"status_code": 406}
        assert fmt == "webtemplate"
        return {"status_code": 200, "status": "success", "template": WEBTEMPLATE}

    monkeypatch.setattr(ferroehr_form_backend, "get_template_ferroehr", fake_get_template)


@pytest.fixture
def webtemplate_ehrbase(monkeypatch):
    """Il WebTemplate che EHRbase serve per il template."""

    async def fake_get_template(request, auth, url_base, url_ecis, template_id,
                                fmt, version):
        if template_id == "adl2_only":
            # EHRbase dichiara la rotta adl2 e risponde 501: di WebTemplate
            # non c'e' nulla
            raise HTTPException(status_code=400, detail="EHRbase does not implement "
                                "the ADL2.0 template API: the server answers 501")
        assert fmt == "webtemplate"
        return {"status_code": 200, "status": "success", "template": WEBTEMPLATE}

    monkeypatch.setattr(ehrbase_form_backend, "get_template_ehrbase", fake_get_template)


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


def test_post_form_di_un_template_non_piu_sulla_piattaforma_dice_che_manca(
    client, ferroehr_auth_headers, fake_redis, forms_dir, monkeypatch
):
    """La lista dei template della pagina puo' essere vecchia: il 404 del
    server diventa la stessa frase usata per Run e Update."""

    async def missing(request, auth, url_base, url_ecis, template_id, fmt, version):
        http_request = httpx.Request(
            "GET", "http://platform/definition/template/adl1.4/gone"
        )
        raise httpx.HTTPStatusError(
            "404 Not Found",
            request=http_request,
            response=httpx.Response(404, request=http_request),
        )

    monkeypatch.setattr(ferroehr_form_backend, "get_template_ferroehr", missing)

    response = client.post("/form/?templateid=gone", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    detail = response.json()["form"]["detail"]
    assert "Template gone is not stored on this platform" in detail
    assert not (forms_dir / "gone.json").exists()


def test_post_form_un_404_della_piattaforma_diventa_template_assente(
    client, auth_headers, fake_redis, forms_dir, monkeypatch
):
    """EHRbase risponde il suo 404 nel formato dell'helper di fetch: la route
    lo traduce nella stessa frase usata per Run e Update."""

    async def missing(request, auth, url_base, url_ecis, template_id, fmt, version):
        raise HTTPException(
            status_code=404,
            detail="HTTP Error: {'error': 'Not Found', 'message': \"Template with "
                   "template_id 'gone' does not exist\"}",
        )

    monkeypatch.setattr(ehrbase_form_backend, "get_template_ehrbase", missing)

    response = client.post("/form/?templateid=gone", headers=auth_headers)

    assert response.status_code == 400
    detail = response.json()["form"]["detail"]
    assert "Template gone is not stored on this platform" in detail
    assert not (forms_dir / "gone.json").exists()


def test_post_form_di_un_template_adl2_spiega_il_motivo(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    response = client.post("/form/?templateid=adl2_only", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    assert "No WebTemplate returned for template adl2_only" in response.json()["form"]["detail"]
    assert not (forms_dir / "adl2_only.json").exists()


def test_post_form_su_sessione_ehrbase_genera_lo_stesso_file(
    client, auth_headers, fake_redis, forms_dir, webtemplate_ehrbase
):
    """EHRbase ha le stesse route dei form: il file salvato e' identico."""
    response = client.post("/form/?templateid=ePrescription", headers=auth_headers)

    assert response.status_code == 200
    form = response.json()["form"]
    assert form["root"]["path"] == "prescription"
    assert form["values"]["ctx/language"] == "en"
    saved = json.loads((forms_dir / "ePrescription.json").read_text())
    assert saved["template_id"] == "ePrescription"
    assert any("Create form: form ePrescription generated and saved" in line
             for line in log_lines(fake_redis))


def test_post_form_ehrbase_senza_webtemplate_lascia_passire_il_motivo(
    client, auth_headers, fake_redis, forms_dir, webtemplate_ehrbase
):
    """Il motivo vero del server, non un messaggio generico del tool."""
    response = client.post("/form/?templateid=adl2_only", headers=auth_headers)

    assert response.status_code == 400
    detail = response.json()["form"]["detail"]
    assert "ADL2.0 template API" in detail
    assert not any(path.name == "adl2_only.json" for path in forms_dir.iterdir())


def test_un_form_creato_su_una_piattaforma_si_legge_sull_altra(
    client, auth_headers, ferroehr_auth_headers, fake_redis, forms_dir,
    webtemplate_ehrbase
):
    """Un solo documento per template: le due piattaforme condividono i file."""
    created = client.post("/form/?templateid=ePrescription", headers=auth_headers)
    assert created.status_code == 200
    client.put("/form/values/?templateid=ePrescription",
               json={"values": {"ctx/composer_name": "Dr House"}},
               headers=auth_headers)

    response = client.get("/form/?templateid=ePrescription",
                          headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json()["form"]["values"] == {"ctx/composer_name": "Dr House"}
    assert response.json()["form"]["root"] == created.json()["form"]["root"]


def test_get_forms_elenco_i_form_salvati(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    response = client.get("/form/forms", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    forms = response.json()["form"]["forms"]
    assert [item["template_id"] for item in forms] == ["ePrescription"]
    assert forms[0]["template_version"] == "2.3"


def test_get_forms_su_sessione_ehrbase_elenco_gli_stessi_file(
    client, auth_headers, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    """I form salvati sono file dello strumento: la lista non dipende dalla
    piattaforma con cui sono stati creati."""
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    response = client.get("/form/forms", headers=auth_headers)

    assert response.status_code == 200
    assert [item["template_id"] for item in response.json()["form"]["forms"]] == [
        "ePrescription"
    ]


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


def test_run_di_un_form_senza_piu_il_template_dice_che_manca(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate, monkeypatch
):
    """Il file del form resta, il template e' della piattaforma: senza quello
    il form non si puo' compilare, e il messaggio deve dirlo."""
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    template_list_gone(monkeypatch, "ferroehr")

    response = client.get("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 400
    detail = response.json()["form"]["detail"]
    assert "Template ePrescription is not stored on this platform" in detail
    assert "uploaded again" in detail


def test_update_di_un_form_senza_piu_il_template_lascia_il_file_stare(
    client, auth_headers, fake_redis, forms_dir, webtemplate_ehrbase, monkeypatch
):
    client.post("/form/?templateid=ePrescription", headers=auth_headers)
    template_list_gone(monkeypatch, "ehrbase")

    response = client.put("/form/?templateid=ePrescription", headers=auth_headers)

    assert response.status_code == 400
    assert ("Template ePrescription is not stored on this platform"
            in response.json()["form"]["detail"])
    assert (forms_dir / "ePrescription.json").exists()


def test_get_forms_segna_il_form_cui_manca_il_template(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate, monkeypatch
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    template_list_gone(monkeypatch, "ferroehr")

    response = client.get("/form/forms", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert response.json()["form"]["forms"][0]["template_present"] is False


def test_l_elenco_dei_form_usa_il_nome_del_file(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    """Il nome del file e' l'id che le route si aspettano: un documento che
    dentro porta un altro id non puo' offrire una voce che non funziona."""
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    saved = json.loads((forms_dir / "ePrescription.json").read_text())
    saved["template_id"] = "altro"
    (forms_dir / "rinominato.json").write_text(json.dumps(saved))

    response = client.get("/form/forms", headers=ferroehr_auth_headers)

    forms = {item["template_id"]: item for item in response.json()["form"]["forms"]}
    assert sorted(forms) == ["ePrescription", "rinominato"]
    # la piattaforma cerca `rinominato` e non ce l'ha: la voce e' marcata
    assert forms["rinominato"]["template_present"] is False
    assert forms["ePrescription"]["template_present"] is True


def test_get_forms_elenco_anche_se_i_template_non_si_possono_leggere(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate, monkeypatch
):
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    async def broken(request, auth, url_base):
        raise HTTPException(status_code=500, detail="server down")

    monkeypatch.setattr(form_route, "get_templates_ferroehr", broken)

    response = client.get("/form/forms", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    forms = response.json()["form"]["forms"]
    assert [item["template_id"] for item in forms] == ["ePrescription"]
    # nessuna bandiera: il motivo vero lo dicono le route d'azione
    assert "template_present" not in forms[0]


def test_cancellare_un_form_non_chiede_il_template_alla_piattaforma(
    client, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate, monkeypatch
):
    """Il template serve per compilare e rigenerare, non per togliere un file."""
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)
    template_list_gone(monkeypatch, "ferroehr")

    response = client.delete("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    assert response.status_code == 200
    assert not (forms_dir / "ePrescription.json").exists()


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


def test_put_form_su_sessione_ehrbase_rigenera(
    client, auth_headers, fake_redis, forms_dir, webtemplate_ehrbase
):
    client.post("/form/?templateid=ePrescription", headers=auth_headers)
    client.put("/form/values/?templateid=ePrescription",
               json={"values": {"ctx/composer_name": "Dr House", "prescription/gone": "x"}},
               headers=auth_headers)

    response = client.put("/form/?templateid=ePrescription", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["form"]["values"] == {"ctx/composer_name": "Dr House"}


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


def test_delete_form_su_sessione_ehrbase_rimuove_il_file(
    client, auth_headers, ferroehr_auth_headers, fake_redis, forms_dir, webtemplate
):
    """Un form creato da FerroEHR si elimina anche da una sessione EHRbase."""
    client.post("/form/?templateid=ePrescription", headers=ferroehr_auth_headers)

    response = client.delete("/form/?templateid=ePrescription", headers=auth_headers)

    assert response.status_code == 200
    assert list(forms_dir.iterdir()) == []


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


@pytest.mark.parametrize("templateid", ["..", "../evil", "a/b"])
def test_generare_un_form_su_ehrbase_non_chiede_il_webtemplate_di_un_id_sospetto(
    client, auth_headers, fake_redis, forms_dir, monkeypatch, templateid
):
    async def fail(*args, **kwargs):  # pragma: no cover - la route non deve arrivarci
        raise AssertionError("the platform must not be asked for this id")

    monkeypatch.setattr(form_route, "generate_form_ehrbase", fail)

    response = client.post(f"/form/?templateid={templateid}", headers=auth_headers)

    assert response.status_code == 400
    assert "Invalid template id" in response.json()["form"]["detail"]
    assert list(forms_dir.iterdir()) == []
