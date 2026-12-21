# Contributing to tbk-mcp

## Reporting a problem

Open an issue with what you asked the assistant, which tool it called and what came back.
**Never paste a production secret key, a real card number or a buyer's data.** Tokens from
the integration environment are fine.

## Adding a doctor rule

1. Add the check to `src/tbk_mcp/doctor.py` with the next free `TBKxxx` id and a line in `RULES`.
2. Link the Transbank documentation that backs it in the pull request.
3. Add a fixture that triggers it and make sure `tests/fixtures/good-node` stays clean.

## Adding a product (Oneclick, Transacción Completa...)

Add the calls to `client.py` with local validation, the tools to `server.py`, a route to
`tests/fake_transbank.py`, and at least one test in `tests/test_live.py` that runs against
the real integration environment.

## Development

```bash
git clone https://github.com/victorbarrera1/tbk-mcp && cd tbk-mcp
python -m venv .venv && . .venv/bin/activate
pip install -e . pytest anyio ruff
pytest                      # simulated Transbank
TBK_LIVE=1 pytest           # also calls the real integration environment
ruff check src tests && ruff format --check src tests
```

## Branches and commits

Branch from `develop` as `feature/<topic>` or `fix/<topic>` and open the pull request against
`develop`. Small commits, one topic each, as `type(scope): description`.
