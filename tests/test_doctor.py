from pathlib import Path

from tbk_mcp import doctor
from tbk_mcp.cli import main

FIX = Path(__file__).parent / "fixtures"


def rules(path):
    return sorted({i.rule for i in doctor.check([path])})


def test_bad_project_hits_every_rule_it_should():
    assert rules(FIX / "bad-php") == [
        "TBK001", "TBK002", "TBK003", "TBK005", "TBK006", "TBK007", "TBK008", "TBK009", "TBK010",
    ]  # fmt: skip


def test_good_project_is_clean():
    assert rules(FIX / "good-node") == []


def test_soap_integration_is_flagged(tmp_path):
    (tmp_path / "pago.php").write_text("$wp = new WebpayNormal($config); // wsdl", "utf-8")
    assert "TBK004" in rules(tmp_path)


def test_integration_secret_is_not_reported_as_a_leak(tmp_path):
    from tbk_mcp.config import INTEGRATION_API_KEY_SECRET

    (tmp_path / "c.py").write_text(f'api_key_secret = "{INTEGRATION_API_KEY_SECRET}"', "utf-8")
    assert "TBK008" not in rules(tmp_path)


def test_node_modules_are_skipped(tmp_path):
    nm = tmp_path / "node_modules" / "x"
    nm.mkdir(parents=True)
    (nm / "a.js").write_text('const v = "https://webpay3g.transbank.cl"; const c = "597055555532";', "utf-8")
    assert rules(tmp_path) == []


def test_cli_exit_codes(capsys):
    assert main(["doctor", str(FIX / "bad-php")]) == 1
    out = capsys.readouterr().out
    assert "checkout.php:3: TBK001 error" in out
    assert main(["doctor", str(FIX / "good-node")]) == 0
