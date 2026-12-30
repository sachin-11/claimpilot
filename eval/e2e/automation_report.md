# Automation vs risk

What would have happened if some drafts had been settled without a reviewer. The product asks a human before every settlement today; this is a simulation on saved eval results.

How to read it: *wrong* is what was seen. *Error rate could be up to* is the upper end of the 95% interval, because a small test with no errors does not prove there are none. *Pessimistic loss* assumes that rate and that each error loses a whole average claim; automating pays off only where a manual review costs more than that.

To claim an error rate below 5% / 2% / 1%, about 73 / 189 / 381 independent claims must be settled automatically in a test without one error.

The claims are synthetic and mostly sit on rule boundaries: neither the automation rate nor the loss is a forecast for real traffic. Suites that share situations are not independent, which makes a pooled interval look narrower than it is.

## All runs pooled

| settle automatically | automated | wrong | overpaid Rs | withheld Rs | error rate could be up to | pessimistic loss per claim Rs |
|---|---|---|---|---|---|---|
| Every draft with a clear decision | 80/97 (82%) | 0 | 0 | 0 | 5% | 4,318 |
| Payments only (a human confirms every rejection) | 61/97 (63%) | 0 | 0 | 0 | 6% | 5,583 |
| Payments up to Rs 1,00,000 | 43/97 (44%) | 0 | 0 | 0 | 8% | 5,872 |
| Payments up to Rs 50,000 | 12/97 (12%) | 0 | 0 | 0 | 24% | 9,561 |
| Payments, digital documents only | 45/97 (46%) | 0 | 0 | 0 | 8% | 7,377 |

Reviews that a perfect system would not need: 4 (SCN-004, SCN-014, SCN-019, SCN-022).

## 20261230-082155_hard_default

| settle automatically | automated | wrong | overpaid Rs | withheld Rs | error rate could be up to | pessimistic loss per claim Rs |
|---|---|---|---|---|---|---|
| Every draft with a clear decision | 26/30 (87%) | 0 | 0 | 0 | 13% | 11,524 |
| Payments only (a human confirms every rejection) | 20/30 (67%) | 0 | 0 | 0 | 16% | 14,425 |
| Payments up to Rs 1,00,000 | 15/30 (50%) | 0 | 0 | 0 | 20% | 14,710 |
| Payments up to Rs 50,000 | 5/30 (17%) | 0 | 0 | 0 | 43% | 17,418 |
| Payments, digital documents only | 20/30 (67%) | 0 | 0 | 0 | 16% | 14,425 |

Reviews that a perfect system would not need: 0.

## 20261230-083228_heldout_default

| settle automatically | automated | wrong | overpaid Rs | withheld Rs | error rate could be up to | pessimistic loss per claim Rs |
|---|---|---|---|---|---|---|
| Every draft with a clear decision | 26/30 (87%) | 0 | 0 | 0 | 13% | 12,243 |
| Payments only (a human confirms every rejection) | 20/30 (67%) | 0 | 0 | 0 | 16% | 15,324 |
| Payments up to Rs 1,00,000 | 15/30 (50%) | 0 | 0 | 0 | 20% | 14,133 |
| Payments up to Rs 50,000 | 3/30 (10%) | 0 | 0 | 0 | 56% | 20,800 |
| Payments, digital documents only | 20/30 (67%) | 0 | 0 | 0 | 16% | 15,324 |

Reviews that a perfect system would not need: 0.

## 20261230-091631_hard_scan_default

| settle automatically | automated | wrong | overpaid Rs | withheld Rs | error rate could be up to | pessimistic loss per claim Rs |
|---|---|---|---|---|---|---|
| Every draft with a clear decision | 22/30 (73%) | 0 | 0 | 0 | 15% | 14,196 |
| Payments only (a human confirms every rejection) | 16/30 (53%) | 0 | 0 | 0 | 19% | 18,489 |
| Payments up to Rs 1,00,000 | 11/30 (37%) | 0 | 0 | 0 | 26% | 19,287 |
| Payments up to Rs 50,000 | 3/30 (10%) | 0 | 0 | 0 | 56% | 21,870 |
| Payments, digital documents only | 0/30 | - | - | - | - | - |

Reviews that a perfect system would not need: 4 (SCN-004, SCN-014, SCN-019, SCN-022).

## 20261230-092139_default

| settle automatically | automated | wrong | overpaid Rs | withheld Rs | error rate could be up to | pessimistic loss per claim Rs |
|---|---|---|---|---|---|---|
| Every draft with a clear decision | 6/7 (86%) | 0 | 0 | 0 | 39% | 41,231 |
| Payments only (a human confirms every rejection) | 5/7 (71%) | 0 | 0 | 0 | 43% | 45,895 |
| Payments up to Rs 1,00,000 | 2/7 (29%) | 0 | 0 | 0 | 66% | 45,075 |
| Payments up to Rs 50,000 | 1/7 (14%) | 0 | 0 | 0 | 79% | 35,446 |
| Payments, digital documents only | 5/7 (71%) | 0 | 0 | 0 | 43% | 45,895 |

Reviews that a perfect system would not need: 0.
