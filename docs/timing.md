# P&R and timing closure

The chip fits the 1x1 tile and meets 10 MHz with room to spare. Worst case still arrives about 14 ns early, and the tightest hold margin is about 0.22 ns. Both stay positive across every temperature, voltage, and process corner. One waiver carries forward, and it is documented below.

![Routed die](routed-die.png)

Look at the dense core in the middle. The horizontal stripes are the standard-cell rows, fully placed with almost no gaps. The vertical lines are the upper metal running over them. There are no empty corners left to grow into, which is why the density numbers below matter.

Timing closes clean. The table gives the full precision. In round numbers, setup never drops below 13 ns and hold never drops below 0.2 ns. No corner has a single violating path.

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

A verdict of PASS means zero violating paths and zero total violation. The tightest setup corner is hot, slow silicon at low voltage. The tightest hold corner is cold, fast silicon at high voltage. That split is expected. Slow silicon threatens setup, fast silicon threatens hold.

The slowest the clock could run is about 18 MHz at the worst corner. Typical silicon reaches about 37 MHz. So at 10 MHz we run at roughly half the worst-case limit. Clock skew is small, about a tenth of a nanosecond against a 100 ns period. Not a concern.

It did not start clean. Before routing there was a 1.5 ns setup miss over a few hundred paths. Detail repair closed it to zero. That is normal.

## How full the tile is

Two numbers get confused, so here they are separated. Placement density describes only the logic the placer can move. Post-fill utilization describes everything on the finished chip, fillers included. Routing only adds wires, so the second number is the post-routing answer.

Placement is tight. Logic covers about 44.6k of 50.4k free square microns, for a density of 0.88 rising to 0.88 after filler adjustment. We asked for 0.60 and the tool raised it because the design does not fit any looser. An early estimate of 87 percent is obsolete now.

What ships is fuller. Standard cells cover about 95 percent of the core. The census is 2,098 standard cells out of 2,741 instances: 278 sequential, 984 multi-input, 160 inverters, 197 timing repair buffers, plus the clock tree of 21 buffers and 8 inverters driving 278 sinks. The rest is fill, taps, and ties. Rows are full at 39, with about 141k of wire and 15k vias.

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

Three electrical rules were checked. Capacitance passes everywhere. The other two do not, and the chip still works. Here is why in plain language.

Fanout fails in 14 places on every corner. Each is a clock leaf buffer driving 17 to 23 flip-flops against a limit of 10. The edges there are slow, around 22 ns. We waived this ourselves in issue 14. Splitting the leafs into smaller groups killed placement outright at 95 percent utilization, so there was no route. We kept the 14 overloaded leafs because setup and hold still pass with margin and both timing-annotated gate simulations pass. That is a judgment call, and it is ours.

Slew fails in 444 places. About 430 are data wires missing a 3 ns limit by roughly 0.2 ns. Those do not matter here because setup has 13 ns to spare. The remaining 14 are the same clock leafs above. The flow still finishes because it treats these as advisories, not hard stops.

| Check | Limit | Violations | Verdict |
|---|---|---:|---|
| design__max_cap_violation__count | 0.20 | 0 | PASS |
| design__max_fanout_violation__count | 10 | 14 | FAIL, waived, see above |
| design__max_slew_violation__count | 3.00 | 444 | FAIL, informational, see above |

Signoff is otherwise green. Zero routing violations after starting from 100. Zero antenna, DRC, overlap, and power-grid violations. Netlist comparison matches. Precheck, plain gate test, and both timing-annotated gate simulations pass.

## Reproduce

* GDS run 46782004190 on main at commit 3cea861, flow tt-gds-action at ttgf26a, PDK gf180mcu at 54435919
* Clock 100 ns from generated SDC with uncertainty 0.25, transition 0.15, input and output delay 20.0, pin load 0.0729
* Timing: runs/wokwi/55-openroad-stapostpnr/summary.rpt and per-corner clock, skew, violator, SDF, and Liberty files
* Area: runs/wokwi/28-openroad-globalplacement/openroad-globalplacement.log and final/metrics.csv with design, timing, clock, and power field names
* Layout: runs/wokwi/final/gds plus the KLayout render copied to docs/routed-die.png
* Prior reports on other commits, including the 0.83 density figure, do not apply to this run
