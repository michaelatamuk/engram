# Security policy

engram is a single-user, local-first application. The server binds to
`127.0.0.1` by default. Exposing it to a network is an explicit choice and
requires a token, an allowed-host list and TLS at the proxy.

## Supported versions

Security fixes land on `main` and on the latest tagged release. Older tags are
updated only when the issue also affects the current line.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting on the **Security** tab of
[`michaelatamuk/engram`](https://github.com/michaelatamuk/engram/security).
Do not open a public issue for an exploitable bug.

Include:

- affected version or commit;
- steps to reproduce;
- impact and any required preconditions;
- a minimal proof of concept, with secrets removed.

## In scope

- authentication, CSRF, Host/Origin checks and rate limits;
- path traversal and vault escape;
- URL capture and SSRF protections;
- secret handling and log redaction;
- prompt-injection boundaries between retrieved text and model instructions;
- dependency and container issues.

## Out of scope

- an attacker with local access to the machine or the vault;
- a malicious model or embedding provider you configured yourself;
- self-XSS and browser-extension interference;
- denial of service from an authenticated single user.

## Operational baseline

If you expose engram:

1. set `ENGRAM_TOKEN`;
2. set `ENGRAM_ALLOWED_HOSTS` to the public hostname;
3. terminate TLS at a tunnel or reverse proxy;
4. keep exactly one worker (`WEB_CONCURRENCY=1`);
5. keep the vault out of the container image and back it up separately.
