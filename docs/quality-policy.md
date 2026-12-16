# Constraints

Last reviewed: 2026-11-24

## Floor

- No new checker suppressions such as `@ts-ignore`, `eslint-disable`, `# noqa`, or type-ignore comments.
- No unimplemented stubs, empty exception handlers, or placeholder TODOs in delivered code.
- No skipped or deleted tests and no removed assertions without an explicit reviewed exception.
- No credentials, uploaded user data, generated results, or local databases in source control.
- This file and its thresholds are never weakened to make a change pass.

## Enforced constraints

| Dimension | Rule and reason | Checked by | Runs at |
|---|---|---|---|
| Python types | Zero mypy errors; domain and application contracts are relied on by every adapter. | `make lint-api` | Task end and CI |
| Lint | Zero Ruff or Oxlint errors; suppressions are not substitutes for fixes. | `make lint-api`, `make lint-web` | Task end and CI |
| Backend coverage | Project coverage >= 90%; safety and approval rules require behavioral evidence. | `make test-api` | Task end and CI |
| Architecture | Zero framework/provider SDK imports in domain or port modules. | `tests/architecture/test_dependency_rules.py` | `make test-api`, CI |
| Dependency security | Zero known Python vulnerabilities and zero high-or-greater npm vulnerabilities. | `make audit` | Task end and CI |
| Secrets | Zero detected secrets in committed changes; findings are always redacted. | `gitleaks/gitleaks-action@v2` | CI |
| Build | FastAPI tests, evaluation smoke, Vite production build, and Astryx doctor all pass. | `make check` | Task end and CI |
| Floor integrity | Zero suppressions, skipped tests, removed assertions, stubs, weakened thresholds, or unreviewed exceptions. | `make floor` | Every review and CI |

## Measured, not yet enforced

| Metric | Baseline | Direction |
|---|---:|---|
| Backend project coverage | 93.6% | Improve while the enforced floor remains 90% |
| Main frontend JavaScript | 1,244.15 kB raw / 396.63 kB gzip | Reduce when production API integration begins |

Performance and accessibility budgets become enforced when Stage 7 provides a running production-connected web flow. Until then, frontend lint, build, and Astryx purity are blocking.

## Exceptions

CSV filename assertion migration (reviewed 2026-12-13, owner repository maintainer, expires 2027-01-03). The migrated assertions preserve their checks and use the SQL identifier derived from each CSV fixture, quoted join identifiers, or the new alphabetical orientation of the same relationship. The guard requires the corresponding replacement in the same diff. Remove this exception after the migration reaches the comparison baseline.

Workspace Home assertion migration (reviewed 2026-12-04; owner: repository maintainer, Workspace Home redesign; expires: 2026-12-18): the legacy duplicate-heading visibility assertion may be replaced by the same-named textbox visibility assertion in `apps/web/e2e/query-workflow.spec.ts`. Stitch's composer uses an accessible input label rather than a second heading. The checker requires the exact replacement in the same diff; all other assertion removals remain failures. This exception removes no behavioral, safety, accessibility or execution coverage. Remove the exception after the migration is in the comparison baseline.

CSV workspace assertion migration (reviewed 2026-12-12, owner repository maintainer, expires 2026-12-26). The first and last pagination range assertions now cover 20-row pages. The workspace entry assertion now checks both the redesigned heading and the CSV inspection action. The floor guard requires these exact replacements. Remove the exception after the migration reaches the comparison baseline.
