# Evaluation report

Regenerate with `python -m evaluation.report`. All figures come from `data/assumptions.json` and `data/interviews.json`.

## Gross margin by plan and band

| Band | Plan | Revenue / yr | Cost to serve / yr | Gross margin | 65% target | Price floor |
| --- | --- | ---: | ---: | ---: | :---: | ---: |
| Small | Seat | $72,800 | $30,327 | 58.3% | Miss | $7.74/learner-mo |
| Small | Cohort | $60,000 | $23,607 | 60.7% | Miss | $3,373/cohort-term |
| Small | Annual | $90,000 | $30,327 | 66.3% | Pass | $86,700 |
| Mid | Seat | $187,200 | $64,440 | 65.6% | Pass | $6.40/learner-mo |
| Mid | Cohort | $150,000 | $46,800 | 68.8% | Pass | $2,675/cohort-term |
| Mid | Annual | $190,000 | $64,440 | 66.1% | Pass | $184,200 |
| Large | Seat | $455,000 | $147,500 | 67.6% | Pass | $6.03/learner-mo |
| Large | Cohort | $300,000 | $99,200 | 66.9% | Pass | $2,835/cohort-term |
| Large | Annual | $380,000 | $147,500 | 61.2% | Miss | $421,500 |

## Buyer preferences (counts)

| Band | Buyers | Seat | Cohort | Annual |
| --- | ---: | ---: | ---: | ---: |
| Small | 3 | 0 | 3 | 0 |
| Mid | 3 | 1 | 1 | 1 |
| Large | 2 | 0 | 0 | 2 |
| **All** | **8** | **1** | **4** | **3** |

Modeled fit agreed with stated preference for 7 of 8 buyers. Disagreements: B3 (Director of Procurement) said Annual, model picked Cohort.

## Buyer outcomes

| Buyer | Band | First choice | Quote | Budget | Margin | Blocked by | Cost cut needed | Fixed share of cost |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| B1 | Large | Annual | $380,000 | $320,000 | 61.2% | 61.2% margin, $380,000 cost vs $320,000 budget | 24% | 50% |
| B2 | Mid | Cohort | $90,000 | $90,000 | 53.6% | 53.6% margin | 25% | 82% |
| B3 | Large | Annual | $380,000 | $280,000 | 61.2% | 61.2% margin, $380,000 cost vs $280,000 budget | 34% | 50% |
| B4 | Mid | Annual | $190,000 | $140,000 | 66.1% | $190,000 cost vs $140,000 budget | 24% | 53% |
| B5 | Small | Cohort | $42,000 | $45,000 | 47.4% | 47.4% margin | 33% | 84% |
| B6 | Small | Cohort | $36,000 | $40,000 | 40.0% | 40.0% margin | 42% | 86% |
| B7 | Mid | Seat | $187,200 | $80,000 | 65.6% | $187,200 cost vs $80,000 budget | 57% | 53% |
| B8 | Small | Cohort | $30,000 | $30,000 | 29.7% | 29.7% margin | 50% | 88% |

## Recommendation

| Band | Lead offer | Why |
| --- | --- | --- |
| Small | None viable | No plan is viable for any of the 3 buyers at list price. Their first choices need a 33%-50% cut in cost to serve at their budgets, and 84%-88% of that cost is fixed per account. |
| Mid | None viable | No plan is viable for any of the 3 buyers at list price. Their first choices need a 24%-57% cut in cost to serve at their budgets, and 53%-82% of that cost is fixed per account. |
| Large | None viable | No plan is viable for any of the 2 buyers at list price. Their first choices need a 24%-34% cut in cost to serve at their budgets, and 50% of that cost is fixed per account. |

## Renewals

| Plan | Logo retention | Expansion | GRR | NRR | 3-yr revenue per $1 of year-1 ARR |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seat | 80% | 8% | 80% | 86.40% | $2.61 |
| Cohort | 85% | 15% | 85% | 97.75% | $2.93 |
| Annual | 90% | 5% | 90% | 94.50% | $2.84 |

## Annual plan activation break-even

- Small: the Annual plan stays above target up to 38.5% activation (base case 35%).
- Mid: the Annual plan stays above target up to 32.0% activation (base case 30%).
- Large: the Annual plan stays above target up to 20.1% activation (base case 25%).

## Sensitivity

| Scenario | Plans passing (of 9) | Buyers with a viable plan (of 8) |
| --- | ---: | ---: |
| Base case | 6 | 0 |
| Activation -20% | 5 | 1 |
| Activation +20% | 4 | 0 |
| Inference cost -50% | 8 | 1 |
| Inference cost +50% | 1 | 0 |
| Fixed per-account cost -50% | 9 | 5 |
