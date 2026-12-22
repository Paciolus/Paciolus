# Paciolus Documentation Index

## Live / Current Documentation

### Product
- `docs/01-product/` — product specs, PRD, current feature guidance

### Technical
- `docs/02-technical/ARCHITECTURE.md` — system architecture, stack, data flow
- `scripts/openapi-snapshot.json` — current API reference (OpenAPI; CI checks it for drift)
- `docs/02-technical/API_REFERENCE_GENERATED.md` — API reference generated in March 2026; out of date
- `docs/02-technical/DEPLOYMENT_ARCHITECTURE.md` — deployment and infrastructure _(outdated, needs update)_
- `docs/02-technical/rfc-multi-currency.md` — multi-currency RFC

### Compliance
- `docs/04-compliance/README.md` — compliance index, current policy versions

### Runbooks
- `docs/runbooks/` — operational runbooks (file parsers, billing launch, pricing guardrails, rate limiter)

## Reference / Historical Documentation

_(These files document past states and decisions. Do not use as current references.)_

- `docs/archive/` — archived planning docs, phase packs, and superseded references
  - `API_REFERENCE-legacy-v0.70.md` — legacy 5-tool API reference
  - `DEPLOYMENT-legacy-v0.16.md` — legacy Sprint 24 deployment guide

## Current Version Reference

The compliance index is the source of current document versions: [`04-compliance/README.md`](04-compliance/README.md).
The data-handling policy is [`04-compliance/DATA_HANDLING_ARCHITECTURE.md`](04-compliance/DATA_HANDLING_ARCHITECTURE.md).
