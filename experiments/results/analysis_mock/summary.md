# Results summary (results_mock.csv)

Successful runs analysed: **255**

## RQ1: plan quality by difficulty (equal compute)

| model_key | condition | tier | runs | valid_rate | constraint_pass | tokens |
|---|---|---|---|---|---|---|
| llama70b | hub | easy | 10 | 1.000 | 1.000 | 1973.600 |
| llama70b | hub | hard | 10 | 0.200 | 0.771 | 3490.900 |
| llama70b | hub | medium | 10 | 0.300 | 0.840 | 2824.200 |
| llama70b | pipeline | easy | 10 | 0.900 | 0.950 | 1815.900 |
| llama70b | pipeline | hard | 10 | 0.200 | 0.743 | 3261.400 |
| llama70b | pipeline | medium | 10 | 0.300 | 0.840 | 2611.200 |
| llama70b | single | easy | 10 | 1.000 | 1.000 | 1600.000 |
| llama70b | single | hard | 10 | 0.200 | 0.743 | 2882.700 |
| llama70b | single | medium | 10 | 0.400 | 0.880 | 2164.800 |
| llama8b | hub | easy | 5 | 0.800 | 0.900 | 1965.000 |
| llama8b | hub | hard | 5 | 0.000 | 0.657 | 3462.000 |
| llama8b | hub | medium | 5 | 0.200 | 0.720 | 2816.200 |
| llama8b | pipeline | easy | 5 | 0.400 | 0.700 | 1790.800 |
| llama8b | pipeline | hard | 5 | 0.200 | 0.714 | 3265.800 |
| llama8b | pipeline | medium | 5 | 0.400 | 0.800 | 2606.000 |
| llama8b | single | easy | 5 | 1.000 | 1.000 | 1529.600 |
| llama8b | single | hard | 5 | 0.200 | 0.714 | 2880.200 |
| llama8b | single | medium | 5 | 0.200 | 0.800 | 2150.800 |

## Compute per condition (is compute matched?)

| model_key | condition | runs | tokens | llm_calls | cost_usd | latency_s | budget_hit | valid_rate |
|---|---|---|---|---|---|---|---|---|
| llama70b | hub | 30 | 2762.900 | 7.000 | 0.000 | 0.100 | 0.000 | 0.500 |
| llama70b | pipeline | 30 | 2562.833 | 5.000 | 0.000 | 0.100 | 0.000 | 0.467 |
| llama70b | single | 30 | 2215.833 | 2.033 | 0.000 | 0.000 | 0.033 | 0.533 |
| llama8b | hub | 15 | 2747.733 | 7.000 | 0.000 | 0.100 | 0.000 | 0.333 |
| llama8b | pipeline | 15 | 2554.200 | 5.000 | 0.000 | 0.100 | 0.000 | 0.333 |
| llama8b | single | 15 | 2186.867 | 2.000 | 0.000 | 0.000 | 0.000 | 0.467 |

## RQ2: supervisor hub, quality and cost vs. review rounds (hard tasks)

| model_key | max_rounds | runs | constraint_pass | valid_rate | rounds_used | tokens | cost_usd |
|---|---|---|---|---|---|---|---|
| llama70b | 1 | 10 | 0.743 | 0.200 | 1.000 | 4981.900 | 0.001 |
| llama70b | 2 | 10 | 0.771 | 0.200 | 1.400 | 4980.000 | 0.001 |
| llama70b | 3 | 10 | 0.714 | 0.100 | 1.800 | 5861.100 | 0.001 |

## RQ3: does an injected error reach the final plan?

| model_key | verification | runs | error_reached_final | verify_steps | checks_failed | valid_rate | tokens |
|---|---|---|---|---|---|---|---|
| llama70b | off | 30 | 0.967 | 0.000 | 0.000 | 0.533 | 2624.300 |
| llama70b | on | 30 | 0.000 | 4.000 | 1.100 | 0.433 | 2554.433 |
| llama8b | off | 15 | 0.867 | 0.000 | 0.000 | 0.467 | 2640.667 |
| llama8b | on | 15 | 0.000 | 4.000 | 1.067 | 0.467 | 2551.867 |

### By injection type

| model_key | verification | inject_type | count | mean |
|---|---|---|---|---|
| llama70b | off | hotel | 20 | 1.000 |
| llama70b | off | weather | 10 | 0.900 |
| llama70b | on | hotel | 20 | 0.000 |
| llama70b | on | weather | 10 | 0.000 |
| llama8b | off | hotel | 10 | 1.000 |
| llama8b | off | weather | 5 | 0.600 |
| llama8b | on | hotel | 10 | 0.000 |
| llama8b | on | weather | 5 | 0.000 |

### Where verification caught the error

| model_key | caught_at | times_caught |
|---|---|---|
| llama70b | hotel | 20 |
| llama70b | weather | 10 |
| llama8b | hotel | 10 |
| llama8b | weather | 5 |

## Totals

| model_key | runs | total_cost_usd | total_tokens |
|---|---|---|---|
| llama70b | 180 | 0.079 | 539839 |
| llama8b | 75 | 0.005 | 190220 |

_Small samples: report these as pilot-study signals, not proven effects._