"""Unit test per app/xdiff.py."""

from __future__ import annotations

from lxml import etree

from app.xdiff import (
    canonicalize_tree,
    diff_strings,
    escape_spaces_in_string,
    split_string_into_lines,
    split_string_into_words,
    unescape_spaces_in_string,
    xdiff,
)


def parse(xml: str):
    return etree.fromstring(xml)


def test_canonicalize_tree_ordina_attributi_e_normalizza_whitespace():
    result = canonicalize_tree(parse('<root b="2" a="1"><x>  hi   there </x></root>'))
    assert result.index('a="1"') < result.index('b="2"')
    assert "<x> hi there </x>" in result
    assert "\n<x>" in result


def test_escape_e_unescape_spazi_roundtrip():
    original = "<a href=\"x y\">text</a>"
    escaped = escape_spaces_in_string(original)
    assert " " not in escaped
    assert unescape_spaces_in_string(escaped) == original


def test_split_string_into_words_preserva_gli_spazi_dentro_i_tag():
    result = split_string_into_words('  <a href="x y">text</a>')
    assert result == ['  <a href="x y">text</a>']


def test_split_string_into_lines_mantiene_i_caratteri_di_a_capo():
    assert split_string_into_lines("a\nb\n") == ["a\n", "b\n"]


def test_diff_strings_identiche_e_vuoto():
    assert list(diff_strings("a\nb\n", "a\nb\n")) == []


def test_xdiff_documenti_identici_restituisce_un_hunk_vuoto():
    # Comportamento attuale: la lista contiene un hunk vuoto.
    assert xdiff(parse("<root><v>1</v></root>"), parse("<root><v>1</v></root>")) == [[]]


def test_xdiff_documenti_diversi_produce_righe_aggiunte_e_rimosse():
    result = xdiff(parse("<root><v>1</v></root>"), parse("<root><v>2</v></root>"))
    lines = [line for hunk in result for line in hunk]
    assert any(line.startswith("@@ hunk #1:") for line in lines)
    assert any(line.startswith("+") for line in lines)
    assert any(line.startswith("-") for line in lines)
