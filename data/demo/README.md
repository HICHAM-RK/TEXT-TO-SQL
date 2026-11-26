# Demo data

This directory contains small, synthetic, non-sensitive datasets used by local examples and deterministic tests. Never place uploaded user data here.

`orders.csv` and `customers.csv` form the Stage 2 multi-file demo collection.
Their shared `customer_id` fields are a relationship proposal only; the user
must explicitly approve that mapping before the reviewed join may execute.
