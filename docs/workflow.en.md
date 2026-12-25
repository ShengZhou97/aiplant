# On-demand making: from an idea to a device, with a tomato box as the example

> Written 2026-12-17. This is a retrospective of what actually happened on aiplant (a desktop hydroponic tomato box) from Dec 8 to Dec 17: all 29 commits in the git log,
> [devlog.md](devlog.md), [status.md](status.md), [build/build-log.md](build/build-log.md), [step9-build.md](step9-build.md),
> [eda-workflow.md](eda-workflow.md) and [tools/check_all.py](../tools/check_all.py).
>
> It is both a retrospective and a manual. Every step lists its **inputs, output files, owner, gate, checks, and the mistakes we made and how we now prevent them**.
> The process was first defined in [process.md](process.md), and lessons on how a person can make AI more accurate are in [workflow-automation.md](workflow-automation.md). This page links to them instead of repeating them. The linked documents are in Chinese.
> The next stage is to turn this into a skill that AI can follow (in `skills/`), plus a 100-point scoring system.

---

## 0. The whole process on one page

**In one sentence**: a person states a need → person and AI agree on the limits → AI designs it, picks the parts, and writes the assembly and purchasing files, with check scripts guarding every step → the person reviews, orders and builds → AI compares real running data with the design → the person accepts the result.

**About “9 steps” and “11 steps”**: the first version (the morning of Dec 8) had 9 steps: discuss → choose a plan → design → BOM → adjust to real parts → assembly → order → build → verify.
Later that day it became **11 steps with exactly one owner each**: human review became its own step 7, and “verify” was split into AI analysis (step 10) and human sign-off (step 11).
When status.md or a commit message says “step 9, build”, it uses the 11-step numbering, and so does this page.

| # | Step | Owner | Main output | Gate (must pass before the next step) | aiplant status |
|---|---|---|---|---|---|
| 1 | Discuss the idea | Human + AI | Discussion notes (not committed round by round) | — | ✅ Dec 8 |
| 2 | Choose the plan | **Human** | `docs/design.md` + brainstorm summary | Human confirms, one commit | ✅ Dec 8 |
| 3 | Design | AI | Dimensions, 3D layout, calculations, circuit block diagram | Layout and thermal checks all pass | ✅ from Dec 8 |
| 4 | BOM and part selection | AI | BOM, module library, comparison reports | Every line has a real supplier, every number has a source | ✅ from Dec 8 |
| 5 | Adjust to the real parts | AI | Updated design | Step 3 checks all pass again | ✅ Dec 8 |
| 6 | Assembly, PCB, purchasing | AI | Assembly guide + animation, schematic, PCB, purchase list, safety list | Assembly matches BOM, DRC 0, netlist 0 differences | ✅ Dec 9–12 |
| 7 | Human review | **Human** | Review record | Human signs off | 🟡 physical part done |
| 8 | Order | **Human** | Orders, prices paid | Everything ordered | ✅ Dec 17 |
| 9 | Build | **Human** (AI guides and records) | Build log, measurements | Powers on and passes the safety checks | 🟡 started Dec 17 |
| 10 | Compare data with the design | AI | Measured vs designed report | — | ⬜ |
| 11 | Acceptance | **Human** | Updated acceptance table | Human signs off | ⬜ |

**The one-command check** (run it after any design change):

```powershell
.venv\Scripts\python tools\check_all.py --check
```

Result on 2026-12-17: all 13 steps passed (20 layout checks, 25 assembly steps, 78 BOM lines, netlist with 103 components / 64 nets, PCB 103/103, 45 pytest tests).

---

## 1. Rules that apply to every step

![How the work is split between human and AI](img/workflow/en/split.svg)
![The design lives only in data files: scripts generate the drawings, tables and checks, and one command guards them all](img/workflow/en/dataflow.svg)

Each of these rules exists because we got burned. Every later step follows them. The source is in brackets.

| Rule | What it means in practice | Why (what happened here) |
|---|---|---|
| **AI never guesses a number** | Every number needs a source: a datasheet page, a product page, a human measurement or a calculation script. If there is none, write “to be checked” and say **how to measure it on arrival** | CO₂ sensor estimated at ¥60, really ¥150. C2913202 was assumed to be the N8R8 version; the lookup said N16R8 (devlog, Dec 8) |
| **Electronics from LCSC first** | Chips, passives and connectors come only from the LCSC store or the EasyEDA library. For whole units (pump, power supply, lamp), search LCSC once, then Taobao | A Waveshare 2.4" screen went into the module library, but the person could not buy it (rule set on Dec 9) |
| **Standard parts, sizes from several sources** | First look up the common sizes on ordinary web pages (2–3 sources) and fit the design to the standard part. Taobao is only for the person to verify | Hole saws, grommets and net cups all have standard sizes; these are cheap and easy to replace (process.md) |
| **Ask what the person already has before adding a part** | Before adding a part, ask “do you have one?” or “which ones does the shop have?”. Start by saying what problem it solves | The person was told to check for an air stone that came with the pump; and had to ask “what is the acrylic tube for?” (workflow-automation, sections 3 and 4) |
| **Measure, then make** | Before printing, drilling or soldering, measure the real thing and compare it with the design. If they differ, fix the design and run all checks first | The top board is really 265, the design said 255 → every hole would have been 5 mm off (build log, 07:11) |
| **Only a person downloads, pays or orders** | AI only prepares the order folder and the parts list. No getting around Taobao captchas, no bulk scraping | A product link showed a captcha. AI did not bypass it and used dimensions supplied by the person (devlog, Dec 8) |
| **Beautiful, but never at the cost of safety** | Consider looks in every choice (one power cord, hidden wires, matching colours). Mains voltage, food contact and overheating always come first | A 220 V aquarium heater cannot go into a box with water → 12 V heating pad. The power supply bay must be flame-retardant |
| **The design lives only in data files** | Dimensions in `cad/params.json`, parts in `hardware/bom.yaml`, circuit in `hardware/circuit/*.yaml`. Drawings, tables and checks are generated by scripts | Change one place and everything downstream updates; if something is missed, a script reports ❌ |
| **No “it is fine” without check data** | Netlist 0 differences, DRC 0, preview images looked at. Confirm that a tool really produced its output file | An Edge screenshot failed silently after the command had already returned (build log, 14:57) |
| **Going back is allowed** | If a later step reveals an earlier mistake, go back to the step where it was made, fix it, and rerun the checks from there | The camera angle was found to be wrong during the build → back to step 3, bird redesigned, STL files regenerated |
| **Commit only when the person asks** | Commit when the person says so. No commit per brainstorm round, one commit when the plan is chosen | Decided by the person (Dec 8) |
| **Walk through each finished block** | Routing table + mounting table + BOM + what to test on arrival + run all checks | Only the walk through water and air paths showed that the air intake tube was missing from the BOM |

---

## 2. Every step in detail

Each step has the same format: **input → output → owner → gate → check scripts → what went wrong**.

### Step 1 · Discuss the idea (Human + AI)

| Item | Details |
|---|---|
| Input | One sentence from the person (aiplant: “grow tomatoes on my desk and let AI look after them”); their budget, space and tools (3D printer, soldering iron, fuse holder) |
| Output | The conversation itself; no file per round |
| Owner | Human and AI together |
| Gate | None. Move on when you can answer: what, what not, how much, where, and who uses it |
| AI's job | Give 2–3 options with their cost for every idea; **actively ask about limits**: budget, size, safety, daily use, what the person already has |

![One sentence is not enough: ask these questions before step 2](img/workflow/en/brief.svg)

**What went wrong**

| What happened | How we prevent it now |
|---|---|
| First idea: 4 plants in 50×35×80 cm, too big for a desk | Ask “where will it stand and how big can it be?” in the first round |
| A control group was added. Then it turned out that AI may misjudge photos and the comparison would show nothing → cancelled; the goal became “grow tomatoes you can eat” | Write goals as **results a person can verify**, not vague claims like “AI does better than humans” |
| AI estimated ¥60 for the CO₂ sensor, really ¥150 | Prices in this phase are always marked “estimate”; the budget table has a “paid” column |

### Step 2 · Choose the plan (Human)

| Item | Details |
|---|---|
| Input | The discussion from step 1 |
| Output | `docs/design.md` (the plan), `docs/acceptance.md` (how each goal is measured and what counts as a pass), brainstorm summary in the devlog |
| Owner | **Human** decides (AI drafts) |
| Gate | Human confirms → one commit |
| Check | By hand: every acceptance item has a test method and a pass criterion |

![An early rendering after the plan was chosen: display box, control box and bird camera. The title in the image is in Chinese, and the look has changed since](cover.png)

**What went wrong**: the plan went v1 → v1.1 → v1.3 (screen and care features added, control group dropped). That is normal. What matters is that every change goes into design.md and the devlog, and does not get lost in the chat.

### Step 3 · Design (AI)

| Item | Details |
|---|---|
| Input | design.md, acceptance.md; real dimensions from the person (display box, bucket …) |
| Output | `cad/params.json` (all dimensions); `cad/layout.py` → 3D preview page + checks; `sim/thermal.py` → thermal report; `hardware/circuit/system.yaml` (pins, power budget, safety interlocks); `docs/step3-design.md` (the reason for every choice) |
| Owner | AI |
| Gate | Layout checks pass, thermal calculation passes, every part has a stated reason |
| Check scripts | `cad/layout.py` (20 checks at the time: lamp distance, water volume, collisions, holes only in the top board, cable fill …), `sim/thermal.py --check`, `pytest tests/test_layout.py tests/test_thermal.py tests/test_pins.py` |

![Water path (labels in Chinese): one food-grade silicone tube; the peristaltic pump runs forward to fill and backward to drain; a high-level float stops the pump in hardware](water_path.png)
![Air path (labels in Chinese): four circuits for aeration, breath, ventilation and circulation](air_path.png)

**What went wrong**

| What happened | How it was found | How we prevent it now |
|---|---|---|
| Lamp only 71 mm from the plant (must be ≥ 100); only 3.8 L of nutrient solution | Caught by the very first layout check | ✅ This is what checks are for: **turn every design requirement into a check** |
| Plan was to heat the nutrient solution and let it warm the air; the calculation showed at most 14 W into the air, and 36–43 W is needed | While writing the thermal calculation | Always calculate key physical quantities, never trust intuition; switched to a PTC air heater |
| Ordinary aquarium heaters run on 220 V and cannot go into a box with water | AI self-check | Safety rule: only 12 V inside the box |
| Two AHT20 sensors share address 0x38 | Reading the datasheet | Pin and address conflicts are covered by `test_pins.py` |
| Is the display box “25×25×60” inside or outside? Assumed outside; the seller said inside | The person asked the seller | Params store the **inside** size and the program adds the wall thickness; unclear dimensions are marked “to be confirmed” |
| Too many extra boards for the person's taste (insulation, base, tray …) | Person reviewing the 3D view | Design for “how annoying is this to assemble?”; show the 3D view at the end of step 3 |
| 2.5 mm acrylic cracks easily when you cut large holes | AI research | Check: no holes in acrylic or in the base, only in the top board |
| Blank 3D preview (a renamed field became NaN) | Person opened the page | The camera is set from the bounding box of the parts, so renaming no longer breaks it |

### Step 4 · BOM and part selection (AI)

| Item | Details |
|---|---|
| Input | Step 3 design; what the person already has; LCSC store, manufacturer data, product pages the person found on Taobao |
| Output | `hardware/bom.yaml` → `docs/bom.md`; module library `library/modules/*.yaml` (every number has a `source`); comparison reports `library/modules/compare/*.md`; for Taobao parts: search words, must-check values and models to avoid |
| Owner | AI researches and organises; the person picks a direction where there is a trade-off, and verifies on Taobao |
| Gate | Every BOM line has a real supplier (LCSC C-number in stock, or a product page checked by the person); every key value has a source; unknowns are marked “to be checked” with how to measure them |
| Check scripts | `tools/bom_report.py` (sources, status, links), `pytest tests/test_library_bom.py` (library format, every number has a source) |

![Standard parts first (labels in Chinese): size 45 net cup, 2.5 cm seedling sponge, Ø5 wicking cord, each with how many to buy and what to measure on arrival](net_cup.png)

**What went wrong**

| What happened | How we prevent it now |
|---|---|
| Part number written from memory (C2913202 taken for N8R8, really N16R8) | Always look up part numbers by LCSC C-number with a tool, never from memory |
| A Waveshare 2.4" screen in the library that the person could not buy | No live source, no “chosen” status |
| Air intake tube missing from the BOM (it was in the 3D model) | In the walk-through, match every object in the 3D model to a BOM line; the assembly check compares them |
| The person was told to look for an air stone that comes with the pump; filter cotton was assumed but missing | Ask what the person has before adding a part |
| The bubble counter was drawn differently from the real product | Find a real product photo before drawing; mark anything imagined as “illustration” |
| With the real bucket size, the check showed at once that the 8 L rim is wider than the display box | Give the person a list of which numbers to look at for each type of part |
| On ESP32-S3 boards with octal PSRAM, GPIO33–37 are all unavailable (only 35–37 had been avoided) | The person downloaded the datasheet and AI checked the original text; the pin rule is now a test |

### Step 5 · Adjust the design to the real parts (AI)

| Item | Details |
|---|---|
| Input | Real values found in step 4 (contact current, inrush current, size, pins) |
| Output | Updated params / system.yaml / layout; `docs/step5-optimize.md` (what changed and why) |
| Owner | AI |
| Gate | All step 3 checks pass again |
| Check scripts | Same as step 3, plus `tools/check_all.py` |

![Adjusted to the real part (labels in Chinese): a 4PDT direction switch; in fill mode the pump signal must pass through the high-level float, whose contact is rated only 0.5 A, so it is not in the pump supply](pump_switch.png)

**What went wrong**

| What happened | How we prevent it now |
|---|---|
| The high-level float contact is rated 0.5 A but was wired directly in the pump supply | For every switch, relay and MOSFET, check rated current ≥ actual current |
| GPIO20 has a USB pull-up at reset; used to read the pump gate, it could start the pump at power-on | It now reads the direction switch; **a test stops it from coming back** (`test_pins.py`) |
| A MOSFET in a DFN package was chosen, then the person said they only have a soldering iron | Ask what the person can solder (iron / hot air / JLC assembly) before choosing a package |
| Moving the high-level signal to the PCF8574 looked attractive, but its weak pull-up could misread or even lift the pump gate | Safety signals never go through an IO expander; show the person the plan before changing it (eda-workflow, section 2) |

### Step 6 · Assembly, PCB and purchasing files (AI)

This is the longest step. It has four parts: assembly, circuit (schematic → PCB), purchasing and safety. Details of the circuit part are in [eda-workflow.md](eda-workflow.md).

| Item | Details |
|---|---|
| Input | Design and BOM from step 5 |
| Output | **Assembly**: `cad/assembly.yaml` → `docs/assembly.md` + step-by-step 3D animation, hole table, top board drawing from `cad/top_board.py`; **circuit**: `netlist.json`, `docs/wiring.md`, schematic and PCB in EasyEDA, Gerber files, `docs/board-review.md`; **purchasing**: `docs/purchase.md`, `lcsc-bom.csv`, `lcsc-mall-bom.csv`; **safety**: `docs/safety-checklist.md` |
| Owner | AI |
| Gate | Parts used in assembly = BOM quantities; schematic netlist and connection table 0 differences; PCB DRC 0, 0 airwires, netlist matches; a person has looked at the Gerber preview |
| Check scripts | `cad/assembly.py`, `hardware/circuit/netlist.py`, `schematic.py`, `pcb.py`, `tools/purchase.py`, `tools/board_review.py`, `pytest tests/test_netlist.py tests/test_assembly_purchase.py`; inside the EDA tool: `draw.py`, `pcb_run.py --step all` (needs a person to log in, so not part of the one-command check) |

![Schematic page 1: grouped by function, with real wires inside each block](schematic_v3_P1.png)
![Control board in 3D: 150×100 mm, two layers, DRC 0, netlist matches](pcb_3d_top.png)
![The tomato bus control box (3D printed); the screen is its windscreen](bus_front.png)

**What went wrong**

| What happened | How it was found | How we prevent it now |
|---|---|---|
| The first schematic “looked too much like AI”: a short wire and a label on every pin | Person looking at the drawing | Group by function and draw real wires inside each block (`schematic.py`) |
| Capacitors rotated 90° had supply and ground swapped, 101 errors at once | Coordinate connectivity check before drawing | Recompute the connectivity from coordinates in Python before drawing; it must match the connection table |
| First autoroute: 0.3 mm ground trace, high current through thin vias; the person called the routing “a bit weak” | Person looking at the drawing | Study routing rules first; draw and lock the high-current copper by hand, then autoroute |
| Bottom silkscreen mirrored twice (text reversed); XH connector bodies hanging over the board edge | **Looking at the 3D view**; DRC does not care | Always export a 3D / preview image for the person. Passing DRC does not mean it is right |
| The fast autorouter put traces on neighbouring pads | DRC | Added a repair pass: remove traces with clearance errors and reroute them with the normal engine |
| 2 oz copper needs an annular ring ≥ 0.254 mm; the vias had 0.152 | The person asked “what is outer copper thickness?” and AI checked the JLCPCB process page | Always compare order settings such as copper weight with the factory's process page; `pcb.py` now checks the annular ring |
| Cloud project: import returns false if the client is not logged in; wires made through the source-data API are not saved to the cloud | Trial and error | Written down in eda-workflow, section 4; wires are added through the canvas API, with automatic retry |
| The “35 °C thermostat” was removed but still appeared in several documents; the air intake was “normally covered” although the exhaust fan runs automatically | Person reading the documents | Search all text for old values after a design change; for every manual step ask “how often, and what if you forget?” |
| After LCSC renumbering, the designators in the purchase list were wrong | Person uploading the parts list | Bug fixed, test added |
| The thermal report still used the old tank | First run of the one-command check with `--check` | An outdated generated file counts as a failure |

### Step 7 · Human review (Human)

| Item | Details |
|---|---|
| Input | Everything from steps 3–6; review drafts prepared by AI (`review-physics.md`, `board-review.md`) |
| Output | Review record: passed, or sent back to which step and why |
| Owner | **Human** |
| Gate | Human signs off |
| Checklist | Watched the assembly animation step by step; the calculations make sense; trade-offs in the comparison reports are decided; total price within budget; safety list checked item by item |

**What went wrong**: the person asked “what if it is 0 °C in winter?” → AI calculated that the PTC would need 68 W, more than the power supply can give → the person chose removable XPS insulation. **One human question changed the design**, so a review draft should start with the conditions the numbers assume, which makes it easy to propose different ones.
The review was also not finished in one go: more design problems turned up during the build (see step 9). In future, step 7 is signed item by item, and **anything that depends on lines of sight or spatial relations needs a picture**.

### Step 8 · Order (Human)

| Item | Details |
|---|---|
| Input | Order folder prepared by AI (Gerber files, previews, parts list, check record, instructions), with the time in its name |
| Output | Orders; prices paid go back into the module library and BOM |
| Owner | **Human** pays and orders; AI only prepares the files |
| Gate | Every part is ordered |
| Check | Rerun DRC and netlist in the EDA tool before ordering; parts list from `tools/lcsc_mall_bom.py` |

![Underside of the board we ordered: connector functions are printed in the bottom silkscreen, so you can read them by flipping the board](pcb_v3_bottom.png)

**What went wrong**: there were 3 versions of the order folder (0325 and 0448 were scrapped, 0558 was used). Scrapped folders must be marked as such, so nobody uploads the wrong one. LCSC quantities follow the minimum order; swapping 3 parts with large minimums for equivalents saved about ¥15. Personal photos and Gerber files with artwork do not go into git (decided by the person).

### Step 9 · Build (Human builds, AI guides and records)

| Item | Details |
|---|---|
| Input | `docs/assembly.md`, `docs/step9-build.md` (order of work and what can run in parallel), arrival checklist `docs/build/arrival-check.md` |
| Output | `docs/build/build-log.md` (each entry: time, step, measurements, problem → fix); measurements go back into the module library and params |
| Owner | **Human** builds; AI checks, updates the design and records |
| Gate | Powers on and passes `safety-checklist.md` |
| Check scripts | `tools/arrival_check.py`; `tools/check_all.py` after every design change |
| Five rules | Test before mounting; add one thing at a time; power up in three stages, mains last; walk through each finished block; take a photo when something goes wrong (step9-build, section 1) |

![Top board holes (labels in Chinese): recalculated for the measured 265×265, avoiding the built-in LED tape and the acrylic](top_board.png)
![Bird camera view (labels in Chinese): on the left the original 35°, blocked by the top board; on the right 55°, the whole plant is visible](camera_view.png)
![The 3D-printed bird that houses the camera](bird_face.png)

**What went wrong** (all of this on Dec 17 alone; everything is in the build log)

| What happened | Who found it | How we prevent it now |
|---|---|---|
| Top board is really 265×265, the design used 255 → holes would be 5 mm off | AI asked the person to measure first | **Measure before drilling**: params now have `top_w / top_d` and the hole table is recalculated |
| The person had already bought Ø35 grommets, the design said Ø50 | Person | Cable fill recalculated for what they had (inner Ø32 → 43 %, passes ≤ 50 %) |
| The top board has built-in LED tape: holes hit either the LEDs or the acrylic | Person | New check “holes avoid LEDs and acrylic”; exhaust fan moved to the rear left corner |
| Nothing was planned to hold the lamp plate (it floated in the 3D model) | **Person** | New printed lamp hangers; every part in the 3D model must now say how it is mounted |
| The sensor cable hole was over the aluminium plate, and the Ø50 hole over its corner | AI, while drawing the top board | Check every hole in a top view |
| Assembly order: drill first, then paint (the hole walls need paint too) | Person asked | The assembly guide states the order and the waiting times |
| The bird camera at 35° looked straight at the top board and lamp, not at the tomato | Person asked “how does the bird see the tomato?” → AI wrote `camera_view.py` | The view check is part of the one-command check |
| The branch was right in front of the lens: 151 of 166 sight lines blocked | **Person** (AI had only considered the box) | `camera_view.py` now tests every sight line against the **real meshes** (bird + branch STL): 0/166 blocked |
| Edge screenshots failed silently: no picture while the person's Edge was open, and the command returned before the background process had finished | AI noticed the picture had not changed | Use a separate Edge profile; **wait for the file, and report an error if it does not appear** |

### Step 10 · Compare data with the design (AI) — not done yet

| Item | Details |
|---|---|
| Input | Running data (temperature, humidity, CO₂, water level, power), photos; the design calculations (`sim/thermal.py`) |
| Output | Measured vs designed report; large differences go back to step 3 (design problem) or step 9 (build problem) |
| Owner | AI |
| Gate | None (handed to step 11) |

### Step 11 · Acceptance (Human) — not done yet

| Item | Details |
|---|---|
| Input | Step 10 report, `docs/acceptance.md` |
| Output | Status of every acceptance item |
| Owner | **Human** |
| Gate | Human signs off |

---

## 3. When to go back

![Going back: when a later step reveals an earlier mistake, return to that step, fix it and rerun the checks from there](img/workflow/en/rollback.svg)

| Found in step | Problem | Go back to |
|---|---|---|
| 4 | No real part fits the design | 3 |
| 5 | The real part does not fit, or its interface is wrong | 3 (structure) or 4 (another part) |
| 7 | Review not passed | The step named in the review record |
| 9 | Design error found during the build | The step among 3–6 where it was made; afterwards redo step 7 only for the changed part |
| 10 | Measurements too far from the design | 3 (design) or 9 (build) |

What really happened: the camera angle was found to be wrong in step 9 → back to step 3, `bird.py` changed and STL files regenerated → step 6, assembly step 14 updated → all 13 check steps passed.

---

## 4. Our mistakes in seven categories (these became rules in the skill)

| Category | What happened here | Rule |
|---|---|---|
| ① Calculating without measuring | Top board 255 vs 265; display box inside vs outside | Measure before making; mark unclear dimensions “to be confirmed” |
| ② Memory and estimates | Part number C2913202; CO₂ sensor price | Every number has a source, or is marked “to be checked” with how to measure it |
| ③ Not asking the person | Air stone, Ø35 grommet, whether they can solder DFN | Ask what the person has and can do before adding a part or choosing a package |
| ④ Changing one place, forgetting another | 35 °C thermostat, outdated thermal report, intake tube missing from the BOM | The design lives only in data files; `check_all --check` catches outdated files; match every 3D object to the BOM |
| ⑤ Checking a simplified model | Sight lines tested against the box but not the branch | Use the real geometry when you can; include “blocks itself” |
| ⑥ Trusting only DRC or a single view | Silkscreen mirrored twice, connectors over the edge, floating lamp plate | Always produce pictures (3D, top view, Gerber preview) for the person |
| ⑦ Tools failing silently | Edge screenshot command returned early; cloud returned false when not logged in | After every tool call, check that the output exists and is new; report failures, never treat them as success |

---

## 5. The real aiplant timeline (used for scoring)

| Date | Progress | Commits |
|---|---|---|
| Dec 8 | Drafts of steps 1–6: plan, design v0.1→v0.4.2, 46 BOM lines, 19 modules, 23 assembly steps | 19 |
| Dec 9 | First schematic, redrawn by function, two-layer PCB fully routed, physical review for step 7 | 4 |
| Dec 10–12 | Design settled (tomato bus, water and air paths, plant side, heating safety), one-command check | 2 |
| Dec 17, early morning | Before ordering: larger vias, cheaper LCSC parts, bottom silkscreen; **the person placed the order** | 2 (including a late cover image) |
| Dec 17, daytime | Step 9: build plan, display box assembled, holes in the top board, bird camera view | 2 |

**Design errors found by the person** (AI had not noticed them first): schematic looked too much like AI, weak routing, too many boards, bubble counter drawn wrong, intake tube missing from the BOM (during the walk-through), unnecessary air stone, floating lamp plate, branch in front of the lens, 2 oz annular ring (prompted by a question), not enough heat at 0 °C (prompted by a question). The scoring system uses this list.

---

## 6. What is still missing (as of Dec 17)

- Steps 10 and 11 have not been done, so there is no real running data.
- The scripts in the one-command check are specific to aiplant (thermal calculation, bird view, top board). The general ones (BOM check, netlist comparison, assembly check, arrival checklist) have not been separated yet ([todo.md](todo.md), item 2).
- The EasyEDA part needs a person to log in, so it is not part of the one-command check.
- There is no check for outdated text, and no required BOM fields for “why is it needed / does the person have one” ([workflow-automation.md](workflow-automation.md), section 2, items 2 and 3).
- The one-command check does not run before commits or in GitHub CI yet.
