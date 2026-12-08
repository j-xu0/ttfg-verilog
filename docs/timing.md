# P&R and timing closure

Silicon proof for TinyStep (`tt_um_j_xu0_stepper`): it fits the tile, routes clean, and meets 10 MHz across all PVT corners. One known waived violation (clock fanout, [#14](https://github.com/j-xu0/ttfg-verilog/issues/14)).

Provenance: GDS run [`46782004190`](https://github.com/j-xu0/ttfg-verilog/actions/runs/46782004190) on `main@3cea861`, flow `tt-gds-action@ttgf26a` (LibreLane/OpenROAD), PDK `gf180mcu@54435919`. Numbers below are pasted from `GDS_logs/runs/wokwi/55-openroad-stapostpnr/summary.rpt` and `final/metrics.{csv,json}` — same names, 4 decimals.

* Tile: **1x1**. Core `51967 um²` (`3.36 3.92 – 343.28 156.8`), die `55712 um²`.
* Clock: **`clk`, period 100.0000 ns (10 MHz)**, propagated, `uncertainty 0.25 / transition 0.15 / input+output delay 20.0 / load 0.0729` (generated SDC).

![Routed die](routed-die.png)

Full GDS + SDF/SPEF per corner: `GDS_logs` artifact of the run above (`runs/wokwi/final/gds/`, `.../55-openroad-stapostpnr/<corner>/`), interactive viewer on the `viewer` job.

## PVT timing (setup / hold)

`PASS = viol == 0 && TNS == 0`. Worst setup is the `rst_n` input path (pays the 20 ns input-delay assumption), not core logic — reg-to-reg is `+68.3649 / +0.2168`.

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

Headroom: `clock period_min 54.91 ns → fmax 18.21 MHz` at worst (`max_ss`); `26.75 / 37.39` nom, `15.00 / 66.65` fast. Skew `~0.11 ns` (latency `2.96–3.07 ns`). Pre-route was `-1.5136 / 247 viol` at `nom_ss` — closed by repair.

## Utilization

Placement — movable logic only (the routability number): placed `44620.63 um²` / free `50439.11 um²`, minimum feasible `0.8800`, new target `0.8846` after filler compensation (`GPL-1002/1003/1004/0063`; requested `0.60` auto-raised via `GPL-0302`). The `87.372%` initial estimate (`GPL-0019`) is superseded by this.

Post-fill — with fillers, what ships: `design__instance__utilization 0.9535` = `stdcell 49552.2 / core 51967`. Routing adds wires, not cells, so this is the post-routing density. Flow metrics (`design__*`):

* `instance__count 2741` (`stdcell 2098`): `sequential 278 / multi_input 984 / inverter 160 / buffer 2 / clock_buffer 21 / clock_inverter 8 / timing_repair 197 / tie 22 / tap 348 / fill 643 / endcap 78`
* `instance__area 51967` (`stdcell 49552.2`: `sequential 20632.7 / multi 19339.7 / repair 4566.0 / fill 2414.7 / inverter 1413.7 / clock_buf 1356.6 …`), `utilization 0.9535`, `rows 39 / sites 23673`, `wirelength 140977 / vias 14872`
* CTS: 17 buffers (`14× clkbuf_8` leaf + `3× clkbuf_16`), 278 sinks, fanout `7:2, 17:2, 18:1, 19:2, 20:5, 21:2, 23:2`

## Limits (honest FAILs included)

Constraints: `MAX_TRANSITION 3.0 / MAX_FANOUT 10 / MAX_CAP 0.20`.

| Check | Violations | Verdict |
|---|---:|---|
| `design__max_cap_violation__count` | 0 (all corners) | PASS |
| `design__max_fanout_violation__count` | 14 (all corners — clock leafs at 17–23 loads) | FAIL, waived [#14](https://github.com/j-xu0/ttfg-verilog/issues/14): fix (`CTS_SINK_CLUSTERING_SIZE 10`) killed placement (`DPL-0036` @ 0.95 util); setup/hold 0/0 + dual-corner SDF green retained |
| `design__max_slew_violation__count` | 444 (`342 nom_ss / 444 max_ss / 265 min_ss / 33 max_tt / 15 nom_tt / 0 ff`) — ~430 data nets at ~3.17 vs 3.0 ns plus the 14 clock leafs at ~22 vs 10 ns | FAIL-informational, flow still passes (`DEFAULT_MAX_TRAN null`); no clock-slew-driven setup/hold violation |

## Signoff

`DRT 0` (`100 → 0`), `antenna 0/0`, `magic_drc 0`, `illegal_overlap 0`, `LVS match`, `power_grid 0`, `latch/unmapped 0`, `precheck PASS`, `gl_test PASS`, `sdf max_ss_125C_3v00 PASS`, `sdf min_ff_n40C_3v60 PASS`. (Run-level red is `viewer`/Pages deploy only.)
