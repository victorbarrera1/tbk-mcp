# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1] - 2026-12-21

### Fixed
- Require Python 3.11, as the MCP SDK 2.x does. Installs on 3.10 failed.
- The first line of the refund tool description was cut mid-sentence.

## [0.1.0] - 2026-12-21

### Added
- MCP tools for Webpay Plus (create, commit, status, refund, capture) and Webpay Plus Mall
  (create, commit, status, refund) over the REST API v1.2.
- Integration environment with the public test credentials by default; production is
  read-only unless `TBK_ALLOW_PRODUCTION_WRITES=yes`.
- `tbk_test_cards`, `tbk_return_url_cases` and the `tbk://flow` resource.
- `tbk-mcp doctor` with rules TBK001 to TBK010, also as an MCP tool.
- `tbk-mcp pay`, `status` and `commit` commands for quick manual tests.

[Unreleased]: https://github.com/victorbarrera1/tbk-mcp/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/victorbarrera1/tbk-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/victorbarrera1/tbk-mcp/releases/tag/v0.1.0
