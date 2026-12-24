# Where to build offshore wind when the aims compete

Offshore wind, protected areas and bottom trawling want the same sea. This study covers the German, Dutch and Danish waters of the eastern North Sea (3 to 9° E, 54 to 58° N) in 1,084 cells of 10 x 10 km and asks two questions first: how much room do different rules leave, and which sites stay good whatever weight one gives to money, nature, fishing and the coast? A third part chooses sites for 10 GW while the final rule is still unknown.

![Net benefit, fishing effort and robust sites](figures/map.png)

*Right: red lines are the wind zones of the maritime spatial plans, the black line surrounds the robust sites.*

## Results

**1. The rules decide the room** (`results/capacity.csv`; GW at an assumed 5 MW per km²)

| Rule | Germany | Netherlands | Denmark |
|---|---|---|---|
| R1: outside existing farms and military areas | 114 | 111 | 243 |
| R2: R1 and outside Natura 2000 | 83 | 84 | 213 |
| R3: only wind zones of the spatial plan, minus existing farms and military areas | 21 | 3 | 130 |

R2 and R3 are different rules and not two degrees of strictness: a plan zone may lie in a protected area. The Danish plan reserves most of its western waters; for the Netherlands only the part north of 54° N is counted, where few zones lie.

**2. Cost and benefit** (`results/economy.json`, `results/economy_cells.csv`; EUR of 2020, plant of 2030)

- Cost of electricity at 7%: 59 EUR/MWh on average, 49 to 69 in the middle 80% of the cells.
- An investor who lives from the market alone gets a positive net present value in 67% of the cells.
- For society every cell is positive at 2, 3 and 4%. The absolute value rests on two assumptions: each MWh displaces 0.30 t of CO2, and a tonne costs 350 EUR (German Environment Agency). Without any climate benefit the mean falls from 8.4 to 2.2 million EUR per MW, and the order of the cells hardly changes (rank correlation 0.98).
- Lost fishing income is small next to these amounts: 133 EUR per MW and year on average, 0.03% of the benefit. A cost-benefit analysis therefore says nothing about fishing, although for a single port the loss can matter. This is the reason for step 3.

**3. Sites that stay good** (`results/mcda.json`, `results/robust_sensitivity.csv`)

Four criteria (net benefit without fishing, protected area, fishing effort, distance to the coast), 5,000 random weight sets, two methods. A cell is robust if it is among the best 10% in at least 80% of the weight sets with both methods.

- 27 cells are robust, all in Danish waters west of Jutland, room for 13.5 GW. The water there is 35 m deep on average, the shore 66 km away, there is no protected area and fishing effort is a third of the mean.
- About half of that room (7.0 GW) lies in wind zones of the Danish plan. The rest is a corridor between the zones that the plan leaves open for other uses not contained in these criteria, for instance shipping.
- 58% of the cells never reach the best 10%.
- The two methods agree well (Kendall correlation 0.88). Leaving out the net benefit or the protected areas changes the ranking most.

| Changed assumption | Robust cells | Of these in the base set |
|---|---|---|
| Direct current from 80 or 150 km instead of 120 km | 31 / 25 | 22 / 25 |
| Floating foundations from 50 m instead of 60 m | 27 | 27 |
| No climate benefit | 24 | 22 |
| Depth and distance cost twice as steep | 24 | 22 |
| Fishing effort of 2015 to 2018 | 25 | 21 |
| Coast affected up to 25 km / 100 km instead of 50 km | 42 / 9 | 23 / 5 |
| Cells compared inside Germany / the Netherlands / Denmark only | 9 / 1 / 12 | 0 / 0 / 12 |

Two warnings follow. The result is most sensitive to how far the coast is thought to be affected, a question of values and not of technology. And the common ranking favours one country: each country plans for itself, and inside German waters nine other cells are robust.

**4. Ten gigawatts now, the rule later** (`results/plan.csv`, `results/plan_evpi.csv`)

Sites for 10 GW are chosen under R1. Later one of the three rules becomes binding. Capacity in closed area is lost with its development cost and is replaced elsewhere at an assumed extra cost of 0.6 billion EUR per GW. There are 27 equally likely futures: three rules, three slopes of cost with depth and distance, three climate costs (150, 350 and 1,000 EUR per tonne).

| Plan | Mean regret, billion EUR | Largest regret | GW lost under R2 / R3 |
|---|---|---|---|
| Best on average | 1.04 | 3.9 | 0.1 / 1.1 |
| Smallest largest regret | 1.47 | 2.3 | 0.1 / 3.3 |
| As if R1 were certain | 2.31 | 5.2 | 0.9 / 7.2 |
| As if R2 were certain | 1.93 | 4.6 | 0.0 / 6.4 |
| As if R3 were certain | 1.23 | 3.7 | 0.1 / 0.2 |

- Planning as if today's room stayed open costs 1.3 billion EUR more on average than the hedged plan. Most of the hedge is simple: go where the spatial plan already has wind zones. Assuming the strict plan zones costs only 0.2 billion EUR more than the best plan.
- Knowing everything in advance would be worth 1.04 billion EUR, 0.8% of the total value of the ten gigawatts. The rule is the most valuable thing to know (0.49), before the climate cost (0.24) and the cost slopes (0.20).
- With half or twice the extra cost of late sites the order of information values stays the same (rule 0.38 and 0.60). With half the cost, planning for R2 comes close to the zones-only plan (1.24 against 1.16).
- All plans put all ten gigawatts in Danish waters. The model compares cells at one electricity price and ignores national targets and grids, so this is a statement about sites and not a proposal who should build.

![Two plans](figures/plan.png)

**5. Work and value added** (`results/jobs.csv`)

Gross figures for the plan that is best on average: about 94,500 years of direct full-time work over the life of the farms, more than half of it for turbines, foundations and other parts and a fifth for 25 years of operation. If between 35% and 57% of the contracts stay in the country, that is 33,000 to 54,000 years of work and a domestic product of 13 to 26 billion EUR. The lost gross value added of bottom trawling is 3.5 million EUR a year.

The coefficients come from one Danish industry study (QBIS 2020, tables 4 and 5, farm of 1 GW built in 2022); the two shares are its values for a farm abroad and at home. They are gross: people who would otherwise work elsewhere are not subtracted. All of it falls to Denmark because the plan does.

## Method

| Step | Content |
|---|---|
| Cells | centre inside an exclusive economic zone; shares are cut from the polygons, overlaps count once |
| Checks | area of the zones within 0.01% of Marine Regions, cells within 0.5% of the clipped zones, fishing effort kept when moved (`results/grid_checks.csv`) |
| Wind | ERA5 at 100 m, 2015 to 2024, generic power curve (320 W/m², 170 m), 15% losses assumed. The same chain gives 49.9% for the farm Horns Rev II, measured are 48.0%; all cells are corrected by this factor. The result, 4,740 full-load hours on average, is still 4% above the 4,550 of the catalogue |
| Investment | Danish Energy Agency. The base plant stands in 30 m of water 60 km from the shore; only differences to it are added, with slopes from the four plants of the catalogue. Direct current from 120 km and floating foundations from 60 m are assumed |
| Electricity | 80.6 EUR/MWh, German market value of offshore wind in 2025, for all three countries |
| CO2 | the electricity price already contains the ETS price, so only the part of the climate cost above it is added |
| Fishing | gross value added per km² in three Dutch areas against the effort there: 415 EUR per MW hour (224 to 1,029 in single areas). All bottom trawling in a farm is taken as lost and not moved elsewhere |
| Nature | gets no price, it appears only as a criterion |
| Coast | farther is better up to 50 km (assumed) |
| Plan | two-stage linear programme (HiGHS); in any block of 3 x 3 cells at most the area of five is built (wakes, assumed); every plan is valued again in all futures with the best replacement |

Double counting is avoided in two places: fishing is removed from the net benefit when it is a criterion of its own, and the ETS price is not counted twice (tests).

## Limits

- The eastern part of the North Sea only. British and Norwegian waters are not in the source of the spatial plans.
- No shipping, cables, birds in flight or wakes between farms. Rows of neighbouring farms would lower the yield of the robust area.
- Fishing effort covers bottom trawls of vessels above 12 m; small coastal boats are missing.
- Land borders for the cable length are simplified. No grid costs on land.
- A screening study, not an assessment of a real site or a legal opinion on a plan. The three rules in step 4 are equally likely by assumption.

## Run

```bash
pip install -e ".[dev]"
bash run_all.sh      # downloads about 60 MB and 35 ERA5 points
pytest
```

## Data

| Data | Source |
|---|---|
| Wind farms, spatial plans, military areas, Natura 2000, fishing effort (ICES) | EMODnet Human Activities |
| Depth | EMODnet Bathymetry |
| Exclusive economic zones | Marine Regions, Flanders Marine Institute, CC BY 4.0 |
| Wind | ERA5, Copernicus Climate Change Service, through Open-Meteo |
| Cost | Danish Energy Agency, Technology Data for Generation of Electricity and District Heating |
| Climate cost | Umweltbundesamt, recommended 350 EUR (2025) per tonne for emissions in 2026, 1% time preference |
| Market value of offshore wind | Deutsche WindGuard, Status of Offshore Wind Energy Development in Germany, first half of 2026 |
| Fishing income per km² | Wageningen Economic Research, report 2021-038, appendix 2 |
| Work and value added per GW | QBIS (2020), Socio-economic impact study of offshore wind, for Danish Shipping, Wind Denmark and Danish Energy |
| Horns Rev II | energynumbers.info, to the end of 2018 |

Code: MIT.
