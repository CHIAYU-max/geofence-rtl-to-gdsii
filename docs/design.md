# Design

This document explains how the geofence engine works: the algorithm, the shift-based receiver sort, the shared
cross-product unit, the cycle budget, how each variant differs from the baseline, and the problems found while
taking the design to layout. Results are in the [README](../README.md).

## Problem

The object arrives first, then six receivers (10-bit X, 10-bit Y each, one per cycle, in any order). The receivers
form a convex hexagon. The design raises `valid` for one cycle with `is_inside` high when the object is strictly
inside the hexagon.

## Algorithm

1. **Sort.** Take receiver 0 as the pivot and order receivers 1-5 by angle around it. Because the hexagon is convex,
   every other receiver lies within the interior angle at the pivot, which is less than 180°. Inside that range the
   sign of the cross product `(Pi − P0) × (Pj − P0)` is a strict, transitive order: `Pi` comes before `Pj` exactly
   when `Pj` is counter clockwise from `Pi`. No angles, divisions or trigonometry are needed. After sorting,
   `P0, P1, …, P5` is the fence in counter-clockwise order.
2. **Check.** The object is inside when it sees every fence edge `Pk → Pk+1` counter clockwise:
   `(Pk − O) × (Pk+1 − Pk) > 0` for all six edges. One failing edge means outside.

The check can reuse the sorting datapath because

```
(Pk − O) × (Pk+1 − Pk) = (Pk − O) × (Pk+1 − O) − (Pk − O) × (Pk − O) = (Pk − O) × (Pk+1 − O)
```

so both steps compute `(A − base) × (B − base)`; only the base point changes (`P0` while sorting, `O` while
checking).

**Boundary.** The comparison is strict (`>`), so an object exactly on a fence edge or on a receiver is reported as
outside. The open regression includes objects on the fence, and the mutation check in `verif/run_verif.sh`
(changing `>` to `>=`) is what confirms this case is actually exercised.

## Block diagram

![Block diagram of the geofence engine](figures/block_diagram.svg)

How to read it:

- **Registers (top).** The seven coordinates sit in one shift chain and move left. P1 and P2 are always the compared
  pair, so the multiplier never needs an index mux. The tail mux refills P5 with a new coordinate (load), with P0
  (check), or with P1 or P2 (sort), and `ccw` decides which of the two goes to the tail. While sorting, P0 holds,
  P1 keeps the later point and P2–P5 shift.
- **Cross-product unit (middle).** The base mux picks the origin (P0 while sorting, obj while checking); the end mux
  swaps P1 and P2 between the two phases. Phase 0 stores `Ax·By` in `prod_q`; phase 1 compares it with `Bx·Ay`.
- **Controller (bottom).** The FSM sequences the enables and reads `ccw` to clear `is_inside`.

The top module `geofence_new.v` only holds the two instances. All coordinate registers are in `u_sort` and have no
reset, because they are always loaded before use.

### Controller

```mermaid
stateDiagram-v2
    [*] --> LOAD : reset
    LOAD --> SORT : 7th coordinate loaded
    SORT --> CHECK : pass 4, rotation step, phase 1
    CHECK --> DONE : 6th edge, phase 1
    DONE --> LOAD : valid = 1 for one cycle
```

| State | Length | What happens |
| --- | --- | --- |
| `S0_LOAD` | 7 cycles | Shift the object and the six receivers into the chain |
| `S1_SORT` | 4 passes × 5 steps × 2 cycles | Bubble sort of P1-P5 around P0; `is_inside` is preset to 1 |
| `S2_CHECK` | 6 steps × 2 cycles | One fence edge per step; `is_inside` is cleared by any edge that is not counter clockwise |
| `S3_DONE` | 1 cycle | `valid` = 1 |

## Receiver sort by shifting

The usual way to sort registers is to compare and swap arbitrary pairs, which needs a wide mux in front of the
multiplier and in front of every register. This design never selects a point by index. P1-P5 form a ring, the
compared pair is always P1 and P2, and every step shifts the ring by one:

- `ccw = 1` (P1 comes before P2): P1 goes to the tail P5, P2 moves up to P1.
- `ccw = 0` (P2 comes before P1): P2 goes to the tail, P1 stays.
- P3 → P2, P4 → P3, P5 → P4 in both cases.

So P1 always carries the latest point in angular order seen so far, and the earlier point goes to the back of the
ring. After four compares P1 holds the latest of the five; the fifth step (`sort_rot`) is a plain rotation that
sends it to the tail. One pass is one bubble-sort pass, and the ring ends up aligned as it started.

One pass with receivers `a…e` in P1-P5 (`M` = later of the pair, `m` = earlier):

| Step | P1 | P2 | P3 | P4 | P5 |
| --- | --- | --- | --- | --- | --- |
| start | a | b | c | d | e |
| 1: compare a, b | M1 = later(a, b) | c | d | e | m1 = earlier(a, b) |
| 2: compare M1, c | M2 | d | e | m1 | m2 |
| 3: compare M2, d | M3 | e | m1 | m2 | m3 |
| 4: compare M3, e | M4 (latest of all five) | m1 | m2 | m3 | m4 |
| 5: rotation | m1 | m2 | m3 | m4 | M4 |

Four passes sort five receivers. The datapath only needs, per register, "shift" or "hold" (P1) and a 2-to-1 choice
(P5); the multiplier inputs come from P1 and P2 only.

During `S2_CHECK` the ring is P0-P5 instead, and it rotates by one per step (P0 → P5), so each of the six fence
edges passes through P1 → P2 once. The object sits in `obj` and does not move.

## Cross-product unit

The baseline has one 11×11 signed multiplier. A cross product takes two cycles:

| Phase | diff_x | diff_y | Result |
| --- | --- | --- | --- |
| 0 | `Ax = P1.x − base.x` | `By = P2.y − base.y` | `Ax·By` stored in `prod_q` |
| 1 | `Bx = P2.x − base.x` | `Ay = P1.y − base.y` | `ccw = prod_q > Bx·Ay` |

Coordinates are 10-bit unsigned, so a difference is 11-bit signed and a product 21-bit signed. Comparing two
products avoids a subtractor and the sign test on its result.

## Cycle budget

| Design | Load | Sort | Check | Done | Cycles / decision |
| --- | --- | --- | --- | --- | --- |
| Baseline (one combinational multiplier) | 7 | 20 steps × 2 = 40 | 6 × 2 = 12 | 1 | **60** |
| Two multipliers | 7 | 20 × 1 = 20 | 6 × 1 = 6 | 1 | **34** |
| Serial shift-add multiplier | 7 | 20 × 2 × 12 = 480 | 6 × 2 × 12 = 144 | 1 | **632** (10.5×) |
| N receivers (`sweep/N_gon`) | N + 1 | 2(N − 2)(N − 1) | 2N | 1 | 60 at N = 6, 1,086 at N = 24 |

## Variants

All variants keep the same coordinate registers, shift sort and FSM states; only the cross-product unit and the
step timing change.

| Variant | Source | Cross-product unit | Controller change | Why |
| --- | --- | --- | --- | --- |
| Baseline | `geofence_new.v`, `geofence_ctrl.v`, `sort_new.v` | One 11×11 multiplier, two phases, `prod_q` | — | Small area at the contest's 30-ns clock |
| Serial multiplier | `sweep/M_serial/src/` | Shift-add, LSB first, 11 cycles per product (the sign bit subtracts), product ready in cycle 12 | New `mul_run` / `mul_done`; phase and step advance only on `mul_done` | Smallest area |
| Two multipliers | `sweep/M_dual/src/` | `Ax·By` and `Bx·Ay` in the same cycle; no `phase`, no `prod_q` | No phase counter; one step per cycle | Fewer cycles, lowest energy |
| Clock gating | same RTL; `compile -gate_clock` in `sweep/CG_*` | unchanged | unchanged | DC replaces the load-enable muxes with integrated clock-gating cells (latch based, minimum 4 bits) |
| N receivers | `sweep/N_gon/src/geofence_ngon.v` | same as baseline | Counter widths and last counts from `` `RECV`` | Scaling study |

`model/ngon_scaling.py` and `model/predicate_model.py` model alternatives that avoid the N² sort (fan selection,
sort-free predicates, an MSB-first sign unit). They have no RTL.

## Problems found during implementation

| Area | Symptom | Cause | Fix |
| --- | --- | --- | --- |
| Clock gating, gate-level sim | SDF simulation of the synthesized netlist fails | Before CTS the gated clock arrives later than the ungated one | None needed: after CTS balances both, post-layout simulation passes |
| Hold sign-off | Fast-corner hold signed off at exactly 0 slack | ICC2 hold fixing had no uncertainty in the fast scenario, PrimeTime signs off with 0.1 ns | 0.15 ns hold uncertainty in both ICC2 scenarios, leaving 0.05 ns margin |
| Clock-gated designs, hold | Gated clock paths fail hold | Extra latency on the gated branch | ICC2 inserts hold buffers, +2% cell area |
| ICC2 corners | The slow corner was not timed with the slow library | A corner silently used the 1.32-V fast library | Bind the corner to the slow PVT explicitly |
| Power grid | VDD rails missing their via stacks | Horizontal METAL5 stripes landed on the rails and blocked the vias | Core ring on METAL5 / METAL6, vertical METAL6 stripes only (`apr/01_init.tcl`) |
| DRC | VIA5.W.1 violations | `via*_fat` bar vias in the tech file, allowed only in seal rings | The flow uses a local tech file without those contact codes |
| LVS | Unlabelled ports | No text on the port shapes | Labels on TEXTn (GDS 131-138) for METALn pins; VDD / VSS labelled on their METAL6 ring segments (`apr/03_out.tcl`) |
| LVS | Two nets merged | DC can leave nets such as `N157` and `n157` in one module, and ICV LVS is case insensitive | `change_names` with a case-insensitive rule before writing the netlist |
| Black-box LVS | A cell type whose Q or QN is unused in every instance (the only EDFFXL in the 10-ns netlist) has no matching layout port | Black-box LVS compares ports by name | Drop Q / QN from the port-list comparison; every net, including those driven by Q and QN, is still matched |
| Parasitics | No StarRC run | The library ships no StarRC tech file | Use ICC2 TLU+ extraction |
