# Security policy

tbk-mcp can move money when it is configured for production. Report anything that could
make it call production without `TBK_ALLOW_PRODUCTION_WRITES`, leak the secret key, or
refund or capture something the user didn't ask for, through GitHub's private
"Report a vulnerability" button on the Security tab. Please don't open a public issue.
