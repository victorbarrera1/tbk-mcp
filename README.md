# tbk-mcp

[![CI](https://github.com/victorbarrera1/tbk-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/victorbarrera1/tbk-mcp/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**An unofficial MCP server for Transbank's Webpay Plus, Chile's most used card payment
gateway.** Your coding assistant (Claude Code, Codex, Cursor, OpenCode...) can create test
payments, confirm them, refund them and check your integration for the mistakes that
usually only show up in production.

![tbk-mcp demo](docs/demo.gif)

> Not affiliated with or endorsed by Transbank. "Transbank" and "Webpay" are trademarks
> of their owners. This project calls their public REST API.

[Español](README.es.md)

## Why

Assistants write Webpay integrations from memory, and memory is out of date: the SOAP
API, `v1.0` URLs, validating `vci`, forgetting the `TBK_TOKEN` case when a buyer cancels.
They also can't try what they wrote, because the flow needs a token, a browser and the
test cards. tbk-mcp gives them the real API in Transbank's integration environment and a
checker that knows the common mistakes.

## Install

Claude Code:

```bash
claude mcp add tbk -- uvx --from git+https://github.com/victorbarrera1/tbk-mcp tbk-mcp
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.tbk]
command = "uvx"
args = ["--from", "git+https://github.com/victorbarrera1/tbk-mcp", "tbk-mcp"]
```

Cursor, Claude Desktop and other clients that use `mcpServers` JSON:

```json
{
  "mcpServers": {
    "tbk": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/victorbarrera1/tbk-mcp", "tbk-mcp"]
    }
  }
}
```

Or install it as a command: `pip install git+https://github.com/victorbarrera1/tbk-mcp`.
Needs Python 3.11 or newer (the MCP SDK 2.x requires it). [uv](https://docs.astral.sh/uv/) runs it without installing.

## What the assistant gets

| Tool | What it does |
| --- | --- |
| `webpay_create` | Creates a transaction and returns the payment URL, a ready HTML form and a test card |
| `webpay_commit` | Confirms the payment after the buyer returns, and says in plain words if it's paid |
| `webpay_status` | Looks up a transaction from the last 7 days |
| `webpay_refund` | Refunds all or part of a payment |
| `webpay_capture` | Captures a deferred-capture authorization |
| `webpay_mall_create`, `_commit`, `_status`, `_refund` | The same for Webpay Plus Mall (several stores, one payment) |
| `tbk_test_cards` | Integration cards that approve or reject, plus the test RUT and password |
| `tbk_return_url_cases` | What your `return_url` receives when a payment succeeds, is cancelled or times out |
| `tbk_doctor` | Checks a project folder for integration mistakes (below) |
| `tbk_config` | Shows the environment and commerce code in use, never the secret |

Resources: `tbk://flow` (the payment flow step by step) and `tbk://test-cards`.

Ask things like *"create a $15.000 test payment and tell me how to pay it"*, *"why is
my return page saying paid when the buyer cancels?"* or *"check this project for Webpay
problems"*.

## The doctor

`tbk_doctor` is also a command, so you can run it in CI:

```bash
tbk-mcp doctor .            # exit 1 on errors
tbk-mcp doctor . --strict   # exit 1 on warnings too
tbk-mcp doctor . --format json
```

It reads PHP, JavaScript, TypeScript, Python, Ruby, Java, C#, Go and config files:

| Rule | Severity | Finds |
| --- | --- | --- |
| TBK001 | error | Production host used with integration credentials |
| TBK002 | warning | A return handler that reads `token_ws` but never `TBK_TOKEN` (cancelled payments) |
| TBK003 | error | Transactions created but never committed |
| TBK004 | error | The old SOAP integration (WebpayNormal, WSDL) |
| TBK005 | warning | API versions older than v1.2 |
| TBK006 | warning | Amounts with decimals (CLP has none) |
| TBK007 | error | A literal `buy_order` longer than 26 characters |
| TBK008 | error | A secret key written in source code |
| TBK009 | warning | Checking `vci` instead of `response_code` |
| TBK010 | warning | A plain `http://` return URL |

The rules are text patterns, not a parser, so treat them as a reviewer's notes: they
can miss things and can be wrong. Reports of either are welcome.

## Safety

- **Integration by default.** Without configuration everything runs against
  `webpay3gint.transbank.cl` with the public test credentials Transbank publishes. No real
  money moves.
- **Production is read-only unless you say otherwise.** With `TBK_ENV=production`,
  `TBK_COMMERCE_CODE` and `TBK_API_KEY_SECRET`, only `webpay_status` works. Create, commit,
  refund and capture also need `TBK_ALLOW_PRODUCTION_WRITES=yes`. Think twice before
  letting an assistant refund real payments.
- **Mistakes are caught before they are sent.** Amounts with decimals, long buy orders,
  bad tokens and `http://` return URLs in production are refused locally.
- **The secret is never returned** by any tool.

| Variable | Default | Meaning |
| --- | --- | --- |
| `TBK_ENV` | `integration` | `integration` or `production` |
| `TBK_COMMERCE_CODE` | `597055555532` | Webpay Plus commerce code |
| `TBK_MALL_COMMERCE_CODE` | `597055555535` | Mall commerce code |
| `TBK_API_KEY_SECRET` | the public integration key | Secret key |
| `TBK_ALLOW_PRODUCTION_WRITES` | unset | `yes` to allow money-moving calls in production |

## Testing

- 31 tests run against a simulated Transbank that checks credentials, field limits and
  the order of calls, and over a real stdio MCP connection.
- 3 more run against Transbank's real integration environment on every CI run: create,
  status, a commit that must fail before payment, and a Mall transaction.
- Not tested automatically: paying on Transbank's form, which needs a browser. Committing
  and refunding an approved payment were tested only against the simulation.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Oneclick and Transacción Completa are the next
products on the list.

## License

[MIT](LICENSE)
