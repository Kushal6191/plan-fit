# Plan Fit

**[Try the live demo](https://kushalankush-plan-fit.streamlit.app/)** (free hosting: if it is asleep, press the wake button and wait about a minute)

**Problem:** Which pricing plan should an AI learning product lead with for small, mid and large universities?  
**What I built:** A pricing and margin model with a dashboard, an Excel version and a check against eight buyer profiles.  
**Result:** 6 of 9 plan and size combinations reach a 65% margin, but none of the 8 buyers has a workable offer. Fixed support cost, not AI cost, is what blocks the sale.  
**Data:** Modeled costs and proxy buyer interviews.

![Plan Fit pricing dashboard](docs/screenshot.png)

A pricing and renewal model for an AI learning partner sold to universities.
It answers one product question: **which offer should we lead with in each
enrollment band, given what buyers want and what it costs us to deliver?**

Three plans are tested against a 65% gross margin target across small, mid and
large institutions, then checked against eight buyer-proxy interviews for
preference and budget fit.

| Plan | How it is priced | Who it suits |
| --- | --- | --- |
| Seat | Per active learner per month | Buyers who only want to pay for real usage |
| Cohort | Per cohort of 100 learners per term | Buyers who pilot in a few programs first |
| Annual | Flat site license per year | Buyers who need a predictable, campus-wide contract |

## Results

<!-- results:start -->
**6 of 9** plan-band combinations reach the 65% gross margin target at list price, but **0 of 8** buyers have any plan that clears margin, budget and their own requirements at once, and **0 of 8** can get their first choice.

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

Buyer first choices across 8 proxy interviews: Cohort 4, Annual 3, Seat 1. The weighted fit model matched 7 of 8 stated choices (in-sample, on the same profiles).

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

| Band | Lead offer | Why |
| --- | --- | --- |
| Small | None viable | No plan is viable for any of the 3 buyers at list price. Their first choices need a 33%-50% cut in cost to serve at their budgets, and 84%-88% of that cost is fixed per account. |
| Mid | None viable | No plan is viable for any of the 3 buyers at list price. Their first choices need a 24%-57% cut in cost to serve at their budgets, and 53%-82% of that cost is fixed per account. |
| Large | None viable | No plan is viable for any of the 2 buyers at list price. Their first choices need a 24%-34% cut in cost to serve at their budgets, and 50% of that cost is fixed per account. |
<!-- results:end -->

Full detail, renewals, activation break-even and sensitivity: [evaluation/report.md](evaluation/report.md).

## What the numbers say

- **Clearing the margin target is not the same as having a sellable offer.**
  Six of nine plan-band combinations reach 65% at list price, yet no buyer has a
  plan that clears margin, budget and their own requirements at the same time.
  A plan only counts for a buyer when all three hold for that buyer.
- **Fixed per-account cost is the binding constraint, not inference.** Support,
  customer success, onboarding and platform costs are 50-88% of what each buyer's
  first choice costs to serve. In the sensitivity table, halving those fixed
  costs makes 5 of 8 buyers viable; halving inference cost makes 1 viable.
- **The product decision follows from that:** a lighter, lower-touch delivery
  model for small and mid institutions would need to be designed and costed
  before launch. That tier is not modeled here.
- **Large buyers ask for Annual, but Annual is exposed to activation.** A flat fee
  absorbs every extra active learner's inference cost, so margin falls as
  adoption succeeds. The report shows the activation rate at which each band's
  Annual price breaks the target.

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -c constraints.txt
python run.py                          # report, README results, Excel model
python -m streamlit run app/dashboard.py
python -m pytest -q
```

`run.py` also writes `outputs/plan_fit_model.xlsx`: the same model as live Excel
formulas over an Assumptions sheet, so finance can change a price or cost and see
every margin update without Python.

## Architecture

```mermaid
flowchart LR
    A[data/assumptions.json] --> E[planfit.economics<br/>revenue, cost to serve, margin]
    I[data/interviews.json] --> B[planfit.buyers<br/>stated choice, weighted fit, budget]
    E --> R[planfit.recommend<br/>quote sizing, lead offer per band]
    B --> R
    A --> N[planfit.renewals<br/>GRR, NRR, 3-year revenue]
    E --> W[planfit.workbook<br/>Excel with live formulas]
    R --> P[evaluation/report.py]
    N --> P
    P --> M[report.md + README results]
    R --> D[Streamlit dashboard]
```

## Method

1. **Cost to serve** per account and year: inference and hosting per active
   learner-month, plus platform, support hours, customer-success time and
   amortized onboarding, all set by band.
2. **Revenue** at list price for each plan, using one representative institution
   per band (enrollment, activation rate, active months, number of cohorts).
3. **Margin check** against 65%, with the lowest list price that would pass.
4. **Buyer proxies**: eight role-based interview profiles (CIO, procurement,
   provost office, deans, program managers) captured with the same five-criterion
   guide. First choices are reported as counts. A transparent weighted-fit model
   explains each choice and flags where it disagrees with what the buyer said.
5. **Quote sizing and requirements**: cohort quotes shrink to fit each buyer's
   budget and are re-checked for margin at that size. Buyers who rate campus-wide
   coverage 4 or 5 only accept plans that cover every enrolled learner.
6. **Renewals**: logo retention and expansion by plan give gross and net revenue
   retention and three-year revenue per dollar of year-one ARR.

## Decisions and trade-offs

- **Rules over a fitted model for buyer fit.** Eight interviews cannot train
  anything. A weighted score with visible weights is easier to challenge in a
  pricing review, and its disagreements are reported rather than hidden.
- **Representative institutions, not a market simulation.** One profile per band
  keeps every number traceable to an input a reviewer can change.
- **Margin at list price.** Discounts are deliberately excluded so the floor
  price is visible. Any discount has to be justified against that floor.
- **Excel export with formulas, not values.** The commercial team keeps working
  in a spreadsheet, and tests confirm the workbook recalculates to the same
  margins as the Python model for valid inputs. The workbook covers plan
  economics only; buyer quotes, renewals and recommendations stay in Python.

## Limits and scope

All costs, prices, budgets and renewal rates are modeled planning assumptions,
not measured vendor quotes or contract data. The eight interviews are
role-based buyer proxies, not named people or institutions, and eight responses
are a direction, not a statistically meaningful sample. The fit model's
agreement with stated choices is measured in-sample on the same profiles, so it
shows the weights are coherent, not that they predict new buyers. Renewal rates
are assumptions per plan, not observed churn, and gross revenue retention is set
equal to logo retention, which assumes churn is unrelated to account size. Taxes, payment terms, discounts,
sales cost and multi-year price locks are out of scope.

---

[Kushal Swaraj Ankush](https://github.com/Kushal6191) · [MIT license](LICENSE)
