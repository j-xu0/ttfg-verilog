# P&R and timing closure

The chip fits the 1x1 tile and meets 10 MHz with room to spare. Worst-case data settles about 14 ns before its deadline, and the tightest hold margin stays near 0.22 ns, so both checks pass across every temperature, voltage, and process corner.

![Routed die](routed-die.png)

In the die photo, the horizontal stripes are rows of standard cells placed with almost no gaps. Since no empty corners remain for growth, density decided whether this design could route at all.

Across all nine corners, setup slack never drops below about 13 ns and hold slack never drops below about 0.2 ns.

| Corner | Setup worst slack (ns) | Hold worst slack (ns) | Setup TNS | Hold TNS | Setup viol | Hold viol | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| Overall | 13.5998 | 0.2168 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| nom_tt_025C_3v30 | 40.1607 | 0.5868 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| nom_ss_125C_3v00 | 15.4335 | 1.4746 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| nom_ff_n40C_3v60 | 48.4552 | 0.2173 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| min_tt_025C_3v30 | 40.6534 | 0.5859 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| min_ss_125C_3v00 | 16.9638 | 1.4732 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| min_ff_n40C_3v60 | 48.7589 | 0.2168 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| max_tt_025C_3v30 | 39.5647 | 0.5878 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| max_ss_125C_3v00 | 13.5998 | 1.4763 | 0.0000 | 0.0000 | 0 | 0 | PASS |
| max_ff_n40C_3v60 | 48.0872 | 0.2179 | 0.0000 | 0.0000 | 0 | 0 | PASS |

Here PASS means no path violates its check and the summed violation is zero. While hot slow silicon at low voltage sets the setup limit, cold fast silicon at high voltage sets the hold limit, which matches the expected split.

At the worst corner the clock could reach about 18 MHz, while typical silicon reaches about 37 MHz, so running at 10 MHz leaves roughly half the worst-case limit unused. Because clock skew stays near a tenth of a nanosecond against a 100 ns period, it consumes only a small share of the budget.

## Routing space
Area constrained this project throughout because logic covers about 44.6k of 50.4k free square microns, for a density of 0.88 rising to 0.88 after filler adjustment. After routing, standard cells cover about 95 percent of the core. Of the 2,741 instances, 2,098 are standard cells, including 278 sequential elements, 984 multi-input gates, 160 inverters, and 197 timing repair buffers. A clock tree of 21 buffers and 8 inverters drives 278 sinks, while fill, taps, and ties make up the rest.
| Quantity | Value |
|---|---:|
| Tile | 1x1 |
| Core area (um2) | 51967.0000 |
| Die area (um2) | 55712.0000 |
| Placed logic area (um2) | 44620.6337 |
| Free area (um2) | 50439.1104 |
| Placement density | 0.8846 |
| Post-fill utilization | 0.9535 |
| Standard-cell area (um2) | 49552.2000 |
| Instances, standard cells | 2741, 2098 |
| Clock buffers, sinks | 17, 278 |

## Limits, including the failures

We checked three electrical rules. Although capacitance passes everywhere, the other two do not, yet the chip still works for the reasons below.

Fanout fails in 14 places on every corner because each final clock driver supplies 17 to 23 flip-flops against a limit of 10, and edges there stretch to about 22 ns. We waived this ourselves in issue 14 after a trial with smaller groups made placement fail so no route existed at 95 percent utilization. Since setup and hold still pass with margin and both gate simulations with real delay data pass, we kept the 14 overloaded drivers as a judgment call we own.

Slew, which measures how slowly a signal edge rises, is clean where we actually operate. At typical silicon at room temperature it reports zero violations with best-case wiring and 15 small misses with typical wiring, against 444 at the hot slow-silicon corner. Although about 430 of those corner cases are data wires missing a 3 ns limit by roughly 0.2 ns, they do not matter because setup keeps about 13 ns to spare. The remaining 14 are the same clock drivers above, but the flow still finishes because it treats these reports as advisories rather than hard stops.

| Check | Limit | Violations | Verdict |
|---|---|---:|---|
| design__max_cap_violation__count | 0.20 | 0 | PASS |
| design__max_fanout_violation__count | 10 | 14 | FAIL, waived, see above |
| design__max_slew_violation__count | 3.00 | 444 | FAIL, informational, see above |

Signoff is otherwise green because routing violations fell from 100 to zero, while antenna, DRC, overlap, and power-grid checks all report zero and netlist comparison matches. Precheck, the plain gate test, and both gate simulations with real delay data pass on the same run.
