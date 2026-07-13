# Security policy

## Supported version

Security fixes target the latest active development branch. No long-term-
support release line has been declared.

## Reporting

Do not disclose a vulnerability publicly before maintainers have had an
opportunity to investigate it. Use GitHub private vulnerability reporting when
available, or contact the repository owner through the verified PlatanoGames
profile.

Include the affected revision, reproduction steps, impact, and a minimal sample
that contains no confidential documentation.

## Security boundary

PGX Docs Studio renders local Markdown and exposes a local web application.
Treat document libraries as untrusted input, keep the service bound to trusted
interfaces, and review changes involving HTML sanitization, file resolution,
cross-references, uploads, or browser execution carefully.
