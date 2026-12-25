# On-demand making: building a device with AI, with a desktop tomato box (aiplant) as the example

[中文](README.md) | **English**

> A process for building hardware with AI. A person describes the need at a computer, decides and builds; AI researches, designs, writes the firmware and makes the drawings.
> aiplant, the box in the picture, is the first example. Its own job is to look after a dwarf tomato (Micro-Tom): heat, water, light and air.

**Website: <https://shengzhou97.github.io/aiplant/index.en.html>** (process, 3D models and test records)

[![Rendering of the complete machine; the plant is an illustration](docs/img/site/hero.jpg)](https://shengzhou97.github.io/aiplant/index.en.html)

⚠️ Started in December 2026 and currently at step 9 of 11 (build). The complete machine has not run continuously yet.

Most documents and code comments are in Chinese. The website's home page, the [process write-up](docs/workflow.en.md) and this file are available in English.

## How the work is split

A person states the need, decides, pays, solders and assembles. AI researches parts, designs the box and the circuit board, writes the firmware, and produces drawings, checks and records. Every step has one owner and a gate that must pass. The [process write-up](docs/workflow.en.md) also lists the mistakes we made and how we now prevent them.

## What is in this repository

| Part | Folder | Contents | Status |
|---|---|---|---|
| Documents | `docs/` | Design, process, acceptance table, build log | In progress |
| On-demand making skill | `skills/on-demand-making/` | The process as steps AI can follow, with gates, scoring and a self-test | Usable; the self-test has not completed a full run |
| Module library | `library/` | Reusable part data with a source for every number | In progress |
| Circuit | `hardware/` | Netlist, schematic and PCB of the control board, generated through the EasyEDA Pro command line | Board soldered and powered |
| Firmware | `firmware/` | ESP32-S3 firmware for the control board (control and safety) and the bird (camera and voice) | Bench testing |
| CAD | `cad/` | Parametric layout, printed parts, collision checks, 3D assembly animation | Printing and assembling |
| Simulation | `sim/` | Condensation, heating power, dehumidifying and CO₂ | Usable |
| Measurements | `measure/` | Raw sensor test data, test records page, live data page | In progress |
| PC side | `pc/` | Daily look at photos and data, adjusting set points | Requirements only |

## Architecture

```
Layer 3  AI decisions (PC + Claude API)    daily: look at photos and data, adjust the recipe
Layer 2  Recipe                            targets for each growth stage; AI may only move them within limits
Layer 1  Real-time control (ESP32-S3)      continuous: closed-loop control + hardware safety, works offline
```

Layer 1 is being tested on the bench. Layers 2 and 3 are not finished.

## Run the checks

Python 3.12 or newer. No hardware, API key or EDA client needed.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -v
```

## License

Not decided yet.
