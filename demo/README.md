# D1/D2 controlled technical-demo package

This package is a fixed, reproducible technical fixture for `portable blender` in `PH` (Philippines). Every file is synthetic or controlled for technical testing. It is not real-time Shopee data, an authorized marketplace snapshot, a legal or customs opinion, a carrier quotation, a profit forecast, or a real inventory recommendation.

## D1 complete-decision inputs

`request.json` fixes the full-decision request. The products, reviews, policy excerpt, logistics rates, cost rates, and inventory inputs are all demo-only with `real_time=false`. `manifest.json` records SHA-256 hashes for every D1 data/config asset. `expected/` contains stable module-level golden fields only; it intentionally contains no Graph output, score, decision result, or report.

`demo_gate_v1` and `demo_scoring_v1` are approved only for controlled technical testing. They must not be copied into production configuration or treated as commercially calibrated rules. The battery attribute is deliberately paired with a manual-review restriction, so this fixture does not claim transport availability.

## D2 boundaries

`d2/` provides the smallest ready, degraded, blocked, and malformed-input fixtures. They are for three-state and input-error tests only. They do not supply a business conclusion.

## Independent recalculation

- M03: prices 1299, 1499, 1699, 1899 PHP yield mean and median 1599 PHP.
- M06: `22 × 10 × 10 / 5000 = 0.44 kg`; chargeable weight is 0.7 kg. The fixture battery restriction yields `unavailable`.
- M07: `12.50 USD × 56 = 700 PHP`; total cost is `700 + 150 + 80 + 32 + 40 + 25 + 20 = 1047 PHP`; at 1600 PHP the contribution margin is 553 PHP.
- M08: `ceil(2 × 3 × sqrt(4)) = 12`; `ceil(10 × 4 + 12) = 52`; `120 / 10 = 12.00` days.

Use the package only to verify deterministic inputs, boundaries, configuration completeness, and golden values. Human review is required before treating any future Demo configuration as approved for wider testing.
