# Stage 5 Checklist

- [x] Parse exactly one SQL statement and reject malformed or stacked SQL.
- [x] Allow only analytical read queries and reject write, DDL, and command statements.
- [x] Resolve relations and fields against the approved Data Catalog and Query Plan.
- [ ] Enforce approved relationships, sensitive-field permissions, functions, and dialect.
- [x] Enforce source capabilities before source planning.
- [x] Apply bounded explain and row/byte resource policy.
- [ ] Revalidate user-edited SQL and invalidate stale validation and approval.
- [ ] Cover SQL, catalog, semantic, and policy drift at authorization.
- [ ] Pass the adversarial SQL suite with zero unsafe source-planning calls.
- [ ] Complete five-axis review and update owning documentation.
- [ ] Pass `make check`, audits, repository hygiene, and CI.
