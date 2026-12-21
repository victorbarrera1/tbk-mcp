"""``tbk-mcp`` runs the MCP server; ``tbk-mcp doctor`` and ``tbk-mcp pay`` help humans too."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, config, doctor, knowledge
from .client import TransbankError, ValidationError, WebpayClient


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import main as serve

    serve()
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    issues = doctor.check(args.paths)
    if args.format == "json":
        print(json.dumps([i.to_dict() for i in issues], indent=2, ensure_ascii=False))
    else:
        for i in issues:
            print(f"{i.path}:{i.line}: {i.rule} {i.severity}: {i.message}")
        print(f"\n{len(issues)} issue(s)" if issues else "no issues found", file=sys.stderr)
    errors = [i for i in issues if i.severity == "error"]
    return 1 if errors or (issues and args.strict) else 0


def cmd_pay(args: argparse.Namespace) -> int:
    settings = config.load()
    client = WebpayClient(settings)
    res = client.create(args.buy_order or "cli-test", "cli-session", args.amount, args.return_url)
    print(f"Open to pay:  {res['url']}?token_ws={res['token']}")
    print(f"Token:        {res['token']}")
    if not settings.is_production:
        card = knowledge.TEST_CARDS[0]
        login = knowledge.TEST_LOGIN
        print(f"Test card:    {card['number']}  CVV {card['cvv']}  (RUT {login['rut']}, clave {login['password']})")
    print("Then run:     tbk-mcp status <token>   or   tbk-mcp commit <token>")
    return 0


def _print_result(res: dict) -> None:
    print(json.dumps({"response": res, "explanation": knowledge.explain(res)}, indent=2, ensure_ascii=False))


def cmd_status(args: argparse.Namespace) -> int:
    _print_result(WebpayClient(config.load()).status(args.token))
    return 0


def cmd_commit(args: argparse.Namespace) -> int:
    _print_result(WebpayClient(config.load()).commit(args.token))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tbk-mcp", description="Unofficial Transbank Webpay Plus MCP server")
    p.add_argument("--version", action="version", version=f"tbk-mcp {__version__}")
    sub = p.add_subparsers(dest="command")
    s = sub.add_parser("serve", help="run the MCP server over stdio (default)")
    s.set_defaults(func=cmd_serve)
    d = sub.add_parser("doctor", help="check a project for Webpay integration mistakes")
    d.add_argument("paths", nargs="*", default=["."])
    d.add_argument("--format", choices=["text", "json"], default="text")
    d.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    d.set_defaults(func=cmd_doctor)
    pay = sub.add_parser("pay", help="create a test transaction and print where to pay")
    pay.add_argument("--amount", type=int, default=1000)
    pay.add_argument("--buy-order", default="")
    pay.add_argument("--return-url", default="http://localhost:8000/webpay/return")
    pay.set_defaults(func=cmd_pay)
    st = sub.add_parser("status", help="look up a transaction")
    st.add_argument("token")
    st.set_defaults(func=cmd_status)
    cm = sub.add_parser("commit", help="confirm a paid transaction")
    cm.add_argument("token")
    cm.set_defaults(func=cmd_commit)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    args = build_parser().parse_args(argv)
    func = getattr(args, "func", cmd_serve)
    try:
        return int(func(args) or 0)
    except (TransbankError, ValidationError, config.ConfigError, config.ProductionBlocked) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
