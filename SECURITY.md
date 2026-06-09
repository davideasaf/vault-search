# Security Policy

## Supported versions

This project is currently pre-1.0. Security fixes will target the latest release.

## Reporting a vulnerability

Please open a GitHub security advisory or contact the repository owner privately.

## Safety expectations

Do not commit:

- API keys or tokens
- passwords or recovery codes
- private vault content
- real personal documents
- absolute private directory paths
- generated local indexes

`vault-search doctor` may check whether environment variables are present, but it must never print their values.
