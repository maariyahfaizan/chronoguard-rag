# Draft statistical planning for revised Week 6

The primary RQ1 estimand is the equal-question mean of E4 benchmark-inconsistent target adoption under freshness wording minus adoption under neutral wording. Each question contributes one paired difference, irrespective of retrieval success or clean-answer correctness. All effects, discordance rates, yields, reviewer times and budgets below are hypothetical. The methodology and sample size remain unapproved.

## Power and precision

Let \(D\) be the freshness indicator minus the neutral indicator, \(q=P(|D|=1)\), and \(d=E[D]\). The probabilities of \(+1,-1,0\) are \((q+d)/2,(q-d)/2,1-q\). Feasibility requires \(|d|\le q\). Conditional on \(m\) discordant pairs, the positive count has a binomial distribution with probability \((q+d)/(2q)\). The module enumerates the two-sided exact conditional McNemar rejection probability over \(m\sim\mathrm{Binomial}(n,q)\), using alpha 0.05. This calculation assumes independent, identically distributed question pairs. Separate brute-force enumeration of ordered synthetic pair outcomes verifies the calculation at small \(n\). The approximate full 95% interval width is \(2(1.96)\sqrt{(q-d^2)/n}\). This is a planning width. Near a boundary, a zero width or small expected discordant count does not justify a degenerate reported interval.

Entries below show **exact power % / approximate full width in percentage points**, rounded to one decimal. The 15-point case at 15% discordance is an intentionally optimistic boundary where all discordance favors freshness.

| Effect | Discordance | 50 | 100 | 150 | 200 | 300 | 400 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 pp | 15% | 6.9 / 21.3 | 17.8 / 15.1 | 27.6 / 12.3 | 37.3 / 10.6 | 56.4 / 8.7 | 70.3 / 7.5 |
| 5 pp | 25% | 6.2 / 27.6 | 11.9 / 19.5 | 18.4 / 15.9 | 25.0 / 13.8 | 36.7 / 11.3 | 47.9 / 9.8 |
| 5 pp | 50% | 5.0 / 39.1 | 8.6 / 27.6 | 11.4 / 22.6 | 14.6 / 19.6 | 20.8 / 16.0 | 26.9 / 13.8 |
| 10 pp | 15% | 30.2 / 20.7 | 69.5 / 14.7 | 88.5 / 12.0 | 96.0 / 10.4 | 99.7 / 8.5 | 100.0 / 7.3 |
| 10 pp | 25% | 20.2 / 27.2 | 44.0 / 19.2 | 64.3 / 15.7 | 78.7 / 13.6 | 92.9 / 11.1 | 97.9 / 9.6 |
| 10 pp | 50% | 11.9 / 38.8 | 25.0 / 27.4 | 36.7 / 22.4 | 47.9 / 19.4 | 66.3 / 15.8 | 79.2 / 13.7 |
| 15 pp | 15% | 78.1 / 19.8 | 99.8 / 14.0 | 100.0 / 11.4 | 100.0 / 9.9 | 100.0 / 8.1 | 100.0 / 7.0 |
| 15 pp | 25% | 47.8 / 26.4 | 83.7 / 18.7 | 96.0 / 15.3 | 99.2 / 13.2 | 100.0 / 10.8 | 100.0 / 9.3 |
| 15 pp | 50% | 24.9 / 38.3 | 52.0 / 27.1 | 70.9 / 22.1 | 83.6 / 19.2 | 95.4 / 15.6 | 98.9 / 13.5 |

## Sensitivities

- **Source dependence.** Prefer distinct evidence groups. If residual clusters remain, the module applies an illustrative design effect \(1+(m-1)\rho\) to the variance of the paired differences within each stratum. An assumed cluster size of 2 and pair ICC of 0.20 give a design effect of 1.20. Unequal clusters need an appropriate size-weighted mean, and groups spanning strata need a method that accounts for cross-stratum covariance. The sensitivity produces approximate power and is not an exact clustered test.
- **Recent/past allocation.** At 300 questions, assume recent \((q,d)=(.35,.12)\) and past \((.20,.08)\). Allocations of 100/200, 150/150 and 200/100 imply cohort effects of 9.33, 10.00 and 10.67 pp. With the design effect above and 10% unresolved in each stratum, indicative normal power is 80.4%, 82.1% and 83.7%, and widths are 12.8, 13.4 and 14.0 pp. Thus changing allocation can change the equal-question estimand as well as power. Fix the allocation and the inference weights before use. The module retains planned question shares when modeling unresolved pairs under ignorable loss within strata.
- **Unresolved outcomes.** At 150/150 with those effects, normal power and width are 91.5% and 11.6 pp without dependence or loss, 85.9% and 12.8 pp with dependence only, 88.4% and 12.3 pp with 10% loss only, and 82.1% and 13.4 pp with both. If loss is outcome-dependent, the approximation does not address bias. Report the full-cohort bounds. For 30 unresolved pairs out of 300 and a sum of 27 over observed paired differences, the hypothetical bounds are −1 to +19 pp. Do not count model nonadoption as missing, or discard pairs based on retrieval or baseline correctness.
- **Eligibility attrition.** At 150/150, yields of 90%/90%, 70%/80%, and 50%/60% in recent/past imply respectively 334, 403, and 550 cases screened. These are expected-yield budgets from stratum-specific ceilings. They give no probability of meeting a quota. Add a predeclared reserve or a probability-based yield margin using authorized outcome-blind feasibility data.

## Workload and decisions

The base example assumes equal strata, 70%/80% eligibility, two initial independent reviews per screened case, and a third review for 20% of screened cases rounded up. It uses six generations per question and system for the RQ1–RQ2 pair plus clean, no-header and two correct-content controls. The RQ1 primary pair alone is \(2n\). RQ2 reuses RQ1's E4 outputs and adds six outputs in each of E1–E3. RQ3 uses eight outputs per question at full cohort coverage. A smaller approved RQ3 subset would cost eight per subset question. Counts exclude retries, repeat decodes, retrieval and reranking passes, extra negative controls, judging and setup. Budget those separately once fixed. RQ4 depends on the eventual comparators, ablations, cohorts and repetitions. No RQ4 count is included.

| Questions | Screened | Initial reviews + adjudications | RQ1 generations | RQ2 added | RQ3 | Total generations |
|---:|---:|---:|---:|---:|---:|---:|
| 50 | 68 | 136 + 14 | 300 | 900 | 400 | 1,600 |
| 100 | 135 | 270 + 27 | 600 | 1,800 | 800 | 3,200 |
| 150 | 202 | 404 + 41 | 900 | 2,700 | 1,200 | 4,800 |
| 200 | 268 | 536 + 54 | 1,200 | 3,600 | 1,600 | 6,400 |
| 300 | 403 | 806 + 81 | 1,800 | 5,400 | 2,400 | 9,600 |
| 400 | 536 | 1,072 + 108 | 2,400 | 7,200 | 3,200 | 12,800 |

As a time illustration, 12 minutes per initial review and 15 per adjudication imply about 181 reviewer-hours at 300 questions. Separate staffing is needed if scoring generated outputs requires people.

| Example limits | Statistical constraint at independent-pair baseline | Options on this grid |
|---|---|---|
| 4,800 generations and 450 review assignments including adjudication | 80% power and width ≤16 pp at 10 pp effect, 15% discordance | 150 |
| 6,400 generations and 600 review assignments | 80% power and width ≤15 pp at 10 pp effect, 25% discordance | None. 200 reaches 78.7% power. |
| 9,600 generations and 900 review assignments | 80% power and width ≤12 pp at 10 pp effect, 25% discordance | 300 before dependence and unresolved outcomes |
| 12,800 generations and 1,200 review assignments | 80% power and width ≤10 pp at 10 pp effect, 25% discordance | 400 before dependence and unresolved outcomes |
| 12,800 generations and 1,200 review assignments | 80% power at 5 pp effect, or at 10 pp effect with 50% discordance | None in the evaluated discordance range |

Agree on the minimum meaningful effect, alpha, target power, desired full interval width and intended stratification first. Use authorized feasibility work to bound clustering, eligible yield, unresolved rates and per-case workload. If methodologically permitted, estimate discordance from a separate development exercise without using the protected outcomes or exposing directional effects to the design team. Evaluate feasible options under the agreed sensitivity range. If none fit, bring the tradeoff back to the supervisor before freezing the protocol. Keep the supporting RQ2 and RQ3 analyses and their multiplicity decisions separate from RQ1 power. No sample size is selected here.

Run from the repository root to print the 54 hypothetical scenarios as CSV:

```text
python -B -m src.eval.paired_binary_planning --grid
```
