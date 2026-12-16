import pytest

from app.xml_parser import NFeParseError, ZipLimits, ZipSecurityError, iter_zip_xml, parse_nfe_xml
from app.xml_parser.nfe import valid_chave
from helpers import DEFAULT_ITEM, make_nfe, make_zip, make_chave


def test_parse_basico():
    d = parse_nfe_xml(make_nfe(5))
    assert d["numero"] == "5" and d["emit_uf"] == "SC" and d["dest_uf"] == "PR"
    it = d["items"][0]
    assert it["ncm"] == "87083090" and it["cest"] == "0100100" and str(it["v_prod"]) == "1000.00"
    assert str(it["v_ipi"]) == "100.00" and it["cst"] == "00" and it["origem"] == "0"
    assert d["data_emissao"].isoformat() == "2026-03-10"


def test_chave_dv():
    assert valid_chave(make_chave(1))
    assert not valid_chave(make_chave(1)[:-1] + "9") or make_chave(1)[-1] == "9"
    assert not valid_chave("123")


def test_xml_invalido_e_estrutura():
    with pytest.raises(NFeParseError):
        parse_nfe_xml(b"<nfe><abc>")
    with pytest.raises(NFeParseError):
        parse_nfe_xml(b"<?xml version='1.0'?><foo/>")


def test_xxe_bloqueado():
    payload = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>'
    with pytest.raises(NFeParseError):
        parse_nfe_xml(payload)
    with pytest.raises(NFeParseError):
        parse_nfe_xml(make_nfe(1, extra_before_root='<!DOCTYPE a [<!ENTITY b "x">]>'))


def test_frete_rateado_do_total():
    it1 = dict(vprod="600.00", vfrete="0.00", vicms="0", vbc="0", vipi="0")
    it2 = dict(vprod="400.00", vfrete="0.00", vicms="0", vbc="0", vipi="0", cprod="P2")
    d = parse_nfe_xml(make_nfe(2, [it1, it2], total_frete=100.0))
    assert [str(i["v_frete"]) for i in d["items"]] == ["60.00", "40.00"]
    assert all(i["frete_rateado"] for i in d["items"])


def test_cancelada_por_protocolo():
    assert parse_nfe_xml(make_nfe(3, cstat="101"))["cancelada"] is True
    assert parse_nfe_xml(make_nfe(3, cstat="100"))["cancelada"] is False


def test_zip_ok_e_ignora_nao_xml():
    z = make_zip({"a.xml": make_nfe(1), "b/c.xml": make_nfe(2), "leia.txt": b"x"})
    out = list(iter_zip_xml(z, ZipLimits()))
    assert sorted(n for n, c in out if c) == ["a.xml", "b/c.xml"]
    assert [n for n, c in out if c is None] == ["leia.txt"]


def test_zip_limite_quantidade():
    z = make_zip({f"{i}.xml": b"<a/>" for i in range(5)})
    with pytest.raises(ZipSecurityError):
        list(iter_zip_xml(z, ZipLimits(max_files=3)))


def test_zip_bomb_ratio():
    z = make_zip({"bomba.xml": b"0" * (1500 * 1024)})
    with pytest.raises(ZipSecurityError):
        list(iter_zip_xml(z, ZipLimits(max_ratio=50, max_file_bytes=2 * 1024 * 1024)))


def test_zip_total_descompactado():
    z = make_zip({"a.xml": b"<a>" + b"x" * 5000 + b"</a>"})
    with pytest.raises(ZipSecurityError):
        list(iter_zip_xml(z, ZipLimits(max_total_bytes=1000)))


def test_zip_invalido():
    with pytest.raises(ZipSecurityError):
        list(iter_zip_xml(b"nao e zip", ZipLimits()))
