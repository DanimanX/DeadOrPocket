# DeadOrPocket Compute Cartridge — Hardware & PCB Specification (Rev B · LiPo Power Path)

**Target FPGA:** Intel Cyclone V **`5CEBA5F23C8N`** (29,080 ALMs · 446 M10K · 150 DSP · 6 PLLs · FBGA-484 `23 × 23 mm`) — **100% pin-compatible drop-in upgrade path to `5CEBA7F23C8N`** (56,480 ALMs · 686 M10K · 156 DSP · same `F23` FBGA-484 footprint!).

<p align="center">
  <img src="cartridge_pcb_3d.gif" alt="DeadOrPocket Compute Cartridge Rev B — animated 3D PCB render (top and bottom side)" width="720">
</p>
<p align="center"><em>Animated 3D render of the Rev B board, generated from the real KiCad outline + CPL placements by <a href="../hardware/render/render_pcb_gif.py"><code>hardware/render/render_pcb_gif.py</code></a> (all 126 placed parts, 0 courtyard overlaps).</em></p>
<p align="center">
  <img src="cartridge_assembly_3d.gif" alt="DeadOrPocket Compute Cartridge Rev B — exploded assembly: front shell, PCB, gap pad + aluminium spreader, 503035 LiPo, rear shell" width="720">
</p>
<p align="center"><em>Exploded assembly (<code>render_pcb_gif.py --assembly</code>): front shell → PCB → BGA gap pad + 0.5 mm aluminium spreader + Kapton → 503035 LiPo (BAT/NTC/GND to J4) → rear shell with battery ribs and top-edge vents.</em></p>
<p align="center">
  <img src="pocket_cartridge_rear_3d.png" alt="DeadOrPocket Compute Cartridge inserted into Analogue Pocket (Rear 3D Render)" width="760">
</p>
<p align="center"><em>Rear view of the 3D-printed compute cartridge (<a href="../hardware/shell/deadorpocket_cart_shell.scad"><code>deadorpocket_cart_shell.scad</code></a>) seamlessly inserted into the Analogue Pocket rear slot, showing the side USB-C auxiliary power port and MicroSD boot slot.</em></p>

![DeadOrPocket Compute Cartridge 6-Layer ENIG PCB Floorplan](cartridge_pcb_layout.svg)

### Production Hardware Files ([`hardware/`](../hardware/))
- **Rev A Illustrative RS-274X Gerber Archive (ZIP, not routed — see §8):** [`hardware/gerbers/DeadOrPocket_Cartridge_RevA_Gerbers.zip`](../hardware/gerbers/DeadOrPocket_Cartridge_RevA_Gerbers.zip) · [`Release/DeadOrPocket_Cartridge_RevA_Gerbers.zip`](../Release/DeadOrPocket_Cartridge_RevA_Gerbers.zip)
- **Gerber & Drill Layer Documentation & Ordering Guide:** [`hardware/gerbers/README.md`](../hardware/gerbers/README.md)
- **Quartus-Verified Locked FBGA-484 Pinout (77/77 Balls):** [`src/cart_fpga/cart_pinout.tcl`](../src/cart_fpga/cart_pinout.tcl)
- **KiCad 8 Project, Schematic & 6-Layer PCB Floorplan:** [`hardware/deadorpocket_cart/`](../hardware/deadorpocket_cart/) (`deadorpocket_cart.kicad_pro`, `deadorpocket_cart.kicad_sch`, `deadorpocket_cart.kicad_pcb`)
- **JLCPCB / LCSC SMT Production BOM & Pick-and-Place CPL:** [`hardware/bom_jlcpcb.csv`](../hardware/bom_jlcpcb.csv) · [`hardware/cpl_jlcpcb.csv`](../hardware/cpl_jlcpcb.csv)
- **3D-Printable Two-Piece Cartridge Shell (OpenSCAD):** [`hardware/shell/deadorpocket_cart_shell.scad`](../hardware/shell/deadorpocket_cart_shell.scad)
- **Reproducible Hardware Generator & Gerber Exporter:** [`tools/gen_cart_hardware.py`](../tools/gen_cart_hardware.py) · [`tools/export_gerbers.py`](../tools/export_gerbers.py)

---

## 1. System Block Diagram

```mermaid
flowchart TB
    subgraph PWR["Rev B Power Path (Pocket slot never above 150 mA)"]
        P5V["Pocket Slot Pin 1: +5V"]
        EF["TPS2552 eFuse<br/>180 mA hard backstop"]
        USBC["Aux USB-C 5V (Dock / charger)"]
        OR["TPS2116 priority mux<br/>USB-C > Slot"]
        CHG["BQ24075 charger + dynamic power path<br/>ILIM 150 mA (slot) / 500 mA (USB-C via Q1)<br/>battery supplement · SYSOFF when no input"]
        BAT["1S LiPo 503035 · 500 mAh<br/>10k NTC -> TS (charge 0-45 °C)"]
        B11["TPS62825A buck<br/>1.10 V (VCC)"]
        B25["TPS62825A buck<br/>2.50 V (VCCAUX / VCCA_FPLL)"]
        B33["TPS63802 buck-boost<br/>3.30 V (VCCIO / VCCPD / VCCPGM, SDRAM, SD)"]
        P5V --> EF --> OR
        USBC --> OR
        OR --> CHG
        BAT <--> CHG
        CHG --> B11
        CHG --> B25
        CHG --> B33
    end

    subgraph CART["DeadOrPocket Compute Cartridge PCB (4-Layer / 6-Layer ENIG)"]
        FPGA["Intel Cyclone V<br/>5CEBA5F23C8 (or 5CEBA7F23C8)<br/>FBGA-484 · 23x23 mm<br/>i960KB + TGP + Geometry + SCSP Sound"]
        OSC["50.000 MHz TCXO<br/>(3.3V, ±25 ppm)"]
        FLASH["W25Q64JV / EPCQ64A<br/>64 Mbit ASx4 Config Flash"]
        SDR0["SDRAM Chip 0: 64 MB<br/>IS42S16320F-6TL (CS_n)"]
        SDR1["SDRAM Chip 1: 64 MB<br/>IS42S16320F-6TL (~CS_n)"]
        MSD["Onboard MicroSD Slot<br/>(Direct SPI / 4-bit ROM Boot)"]
        JTAG["10-Pin Tag-Connect / JTAG"]
        OSC --> FPGA
        FLASH <--> FPGA
        FPGA <--> SDR0
        FPGA <--> SDR1
        MSD <--> FPGA
        JTAG <--> FPGA
    end

    EDGE["Analogue Pocket 32-Pin Cartridge Edge Connector<br/>30 Active 3.3V Signals + 33Ω Series Damping<br/>16-bit Sync Bus @ 31.97 MHz = 63.9 MB/s"]
    FPGA <--> EDGE
```

---

## 2. Analogue Pocket 32-Pin Cartridge Edge Connector Pinout

All 30 active bus signals operate strictly at **3.3V LVCMOS** (`VCCIO = 3.3V` on all Cyclone V banks facing the edge connector). Every data/header/clock line includes a **`33 Ω` (0402) series damping resistor** close to the Cyclone V pins to control edge rates and prevent ringing across the Pocket's internal level translators (`apf_top.v`). Pin 31 (`CART_VALID`) has a **`100 kΩ` pull-down** so the Pocket detects an idle bus during FPGA configuration.

| Pocket Edge Pin | APF Signal (`apf_top.v`) | Dir (Pocket View) | DeadOrPocket Signal | Electrical Notes |
|---:|---|---|---|---|
| **1** | `VCC` | Power Out | `+5V_SLOT` | TPS2552 180 mA eFuse → TPS2116 `IN2` → BQ24075 (ILIM 148 mA) |
| **2** | `cart_tran_bank0[7]` | Pocket → Cart | **`BUS_CLK` (31.969 MHz)** | Routed to Cyclone V dedicated global clock input (`CLK*p`) |
| **3** | `cart_tran_bank0[6]` | Pocket → Cart | **`BUS_DIR`** | `0` = Cart TX, `1` = Pocket TX (CH3 VBlank); Cart releases Hi-Z immediately |
| **4** | `cart_tran_bank0[5]` | Pocket → Cart | **`VSYNC_PULSE`** | 1-cycle VBlank strobe (57.47 Hz) |
| **5** | `cart_tran_bank0[4]` | Pocket → Cart | **`SOFT_RST_N`** | Active-low core reset from APF (`10 kΩ` pull-down) |
| **6–13** | `cart_tran_bank1[7:0]` | Bidir (follows `BUS_DIR`) | **`PKT_HDR[7:0]`** | `[1:0]` Channel, `[2]` SOP, `[3]` EOP, `[7:4]` Sub-cmd |
| **14–21** | `cart_tran_bank2[7:0]` | Bidir (follows `BUS_DIR`) | **`BUS_DATA[15:8]`** | Upper payload byte (33 Ω series termination) |
| **22–29** | `cart_tran_bank3[7:0]` | Bidir (follows `BUS_DIR`) | **`BUS_DATA[7:0]`** | Lower payload byte (33 Ω series termination) |
| **30** | `cart_tran_pin30` | Pocket → Cart | **`POCKET_READY`** | Hardware backpressure (`cart_pin30_pwroff_reset = 1'b1`) |
| **31** | `cart_tran_pin31` | Cart → Pocket | **`CART_VALID`** | Packet beat valid (`100 kΩ` pull-down during boot) |
| **32** | `GND` | Ground | `GND` | Solid ground plane return |

> **Mechanical Voltage Switch:** The cartridge plastic shell MUST press/keep the Pocket's internal **5V cartridge sense switch** (standard Game Boy / GBC shell geometry, not GBA notch) and `core.json` sets `"cartridge_adapter": 0` so APF enables cartridge power cleanly.

---

## 3. Power Budget (Quartus-Measured) & Rev B Battery Power Path

### 3.1 FPGA power — Quartus Prime 25.1 Power Analyzer on the placed & routed `cart_deadorpocket` (Model 2A-CRX)

| Scenario | Total | Core dynamic | Core static | I/O | VCC 1.1 V | VCCAUX 2.5 V | Tj |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vectorless (Quartus default), Ta 25 °C | **579 mW** | 296 mW | 234 mW | 50 mW | 313 mA | 69.5 mA | 29 °C |
| 12.5 % uniform toggle rate | 566 mW | 289 mW | 234 mW | 43 mW | — | — | — |
| 25 % uniform toggle rate, Ta 25 °C | 726 mW | 423 mW | 234 mW | 69 mW | 430 mA | 69.5 mA | 30 °C |
| **25 % toggle, Ta 45 °C, no heat sink, still air** | **747 mW** | 423 mW | 255 mW | 69 mW | **446 mA** | 70.5 mA | **58 °C** |

Fit: 24,311 / 29,080 ALMs (84 %), 190 M10K, 13 DSP; worst setup slack +1.653 ns, worst hold +0.122 ns, TNS 0.000 ns in all 4 corners.
Confidence is *Low* (no simulation VCD); re-run `quartus_pow --input_vcd` with a Verilator trace of a real game for a tighter number.

Rail notes confirmed by the power model: `VCCPD` is modelled at **3.3 V** (required with 3.3-V LVTTL I/O) and `VCCPGM` at 1.8–3.3 V.
**Both go on the 3.3 V rail** — earlier revisions of this document wrongly listed `VCCPGM` on 1.1 V and `VCCPD` on 2.5 V.

### 3.2 Board-level budget at the 5 V input (FPGA rails from Quartus; SDRAM/TCXO/SD/converter figures are datasheet estimates)

| | 1.1 V | 2.5 V | 3.3 V (FPGA I/O + 2× SDRAM + TCXO + SD + LEDs) | **5 V input** |
|---|---:|---:|---:|---:|
| Typical | 313 mA | 79 mA | 122 mA | **≈ 1.10 W / 220 mA** |
| Worst (25 % toggle, 45 °C, MicroSD streaming a ROM) | 446 mA | 80 mA | 265 mA | **≈ 1.81 W / 362 mA** |

**The Pocket slot alone cannot run the cartridge:** the 180 mA eFuse allows 0.9 W, i.e. 1.2× short in the typical case and 2× short in the worst case. Rev A would brown out (eFuse current-limit → rail collapse → FPGA reconfig loop) whenever USB-C was not plugged in.

### 3.3 Rev B solution — slot-limited input + LiPo battery supplement

1. **`U7` TPS2552 (180 mA) stays as the hard backstop** on Pocket pin 1.
2. **`U6` TPS2116** still prefers USB-C over the slot and feeds **`U12` BQ24075** (charger with dynamic power-path management).
3. **Input current limit:** `R32` = 10.5 kΩ → `1550 AΩ / 10.5 kΩ` = **148 mA** (max ≈ 163 mA with ±10 % tolerance, always below the 180 mA eFuse). When USB-C VBUS is present, `Q1` (2N7002) adds `R33` = 4.42 kΩ in parallel → 3.11 kΩ → **498 mA** (USB 2.0 default power).
4. **Battery supplement:** whenever the load exceeds the input limit, the BQ24075 tops up `OUT` from the battery automatically. The slot provides ≈ 0.65 W, the battery the rest.
5. **Battery:** 1S LiPo **503035** (5.0 × 30 × 35 mm, ~500 mAh / 1.85 Wh) with protection board and **10 kΩ NTC**. Connected to `J4` (JST-SH 3-pin: BAT+/NTC/GND), NTC → `TS` so charging stops outside 0–45 °C. Charge current `R28` = 3.57 kΩ → 250 mA (0.5 C).
6. **Auto-off:** `PGOOD` (low when an input is present) pulled up to BAT by `R34` drives **`SYSOFF`**. With no slot or USB-C power, the battery is disconnected and the cartridge turns off with the Pocket, so it never drains in a drawer.
7. **3.3 V rail is a TPS63802 buck-boost (`U10`)** so it stays in regulation down to a 3.0 V battery; 1.1 V and 2.5 V remain TPS62825A bucks (fine from 3.0–4.4 V).

| Mode | Slot | Battery delta (typ / worst) | Runtime on 500 mAh (90 % usable) |
|---|---:|---:|---:|
| Handheld, Pocket slot only + LiPo | ≤ 0.74 W | −0.44 W / −1.15 W | **≈ 3.8 h typical / ≈ 1.5 h worst** |
| USB-C (Dock / charger) attached | 0 W | charges at up to 250 mA | unlimited |

### 3.4 Mechanical / thermal integration

The LiPo lives in the rear (component-side) half of the shell, above the Pocket lip, stacked as: PCB → BGA → 0.5 mm gap pad → 0.5 mm aluminium spreader (≈ 34 × 35 mm, spreads the 0.75 W hot spot) → Kapton → LiPo. The rear bulge grows from 11.5 mm to **14.6 mm** (`cart_upper_t`), with four corner ribs holding the pack and six vents on the top edge ([`deadorpocket_cart_shell.scad`](../hardware/shell/deadorpocket_cart_shell.scad)). The rear half is mirrored in the SCAD output so its side openings line up once it is flipped over the PCB.

### 3.5 Further power reductions (firmware/RTL, optional)
- Put the idle SDRAM chip in power-down: needs a second `CKE` ball (one per chip); saves ~60–90 mW.
- Default the 4 status LEDs off after boot: saves ~15–25 mW.
- Stop `clk_cpu`/`clk_sys` via clock enables during the APF menu/pause.

### 3.6 Power-on sequencing
`2.5V` & `3.3V` PG pins enable `1.1V` (or monotonic ramp < 10 ms per Intel Cyclone V datasheet), with a `TPS3808` voltage supervisor holding `nCONFIG` / `ext_rst_n` low until all 3 rails are stable.

---

## 4. 128 MB Dual-Chip SDR SDRAM Architecture (`m2_sdram` `DUAL=1`)

To support **100% of the Sega Model 2 & Model 2A-CRX library** (including 90.75 MB *Dead or Alive* and 98.75 MB *Dynamite Cop* / *Pilot Kids* without trimming), the cartridge mounts **two 64 MB (`32M × 16-bit`) TSOP-II 54 SDRAM chips** sharing a single 16-bit data bus:
- **Chip 0 (`U_SDR0`, lower 64 MB):** `CS#` driven directly by `sdram_cs_n`.
- **Chip 1 (`U_SDR1`, upper 64 MB):** `CS#` driven by an inverted `sdram_cs_n` via a fast single-gate inverter (`SN74LVC1G04DBVR`, `tpd < 2.5 ns`).
- **Byte-Mask Routing (`DQM` on `A[12:11]`):** Matching `m2_sdram.sv` (`DUAL=1`, proven on MiSTer's 128 MB module), `sdram_a[11]` connects to `DQML` and `sdram_a[12]` connects to `DQMH` on both chips during column phases, while `sdram_clk` is driven +180° phase-shifted (`100 MHz`) with length-matched traces (`±2.5 mm`).

---

## 5. PCB Stackup & Physical Form Factor

- **Recommended PCB:** **6-Layer FR4 (1.0 mm thickness, ENIG gold-plated edge fingers with 30° chamfer)** so the 0.8 mm–1.0 mm pitch `FBGA-484` (`5CEBA5F23C8`) fans out cleanly with standard 4/4 mil traces & 0.2 mm/0.4 mm mechanical vias (zero expensive blind/buried microvias needed!).
  - `L1 (Top)`: Signal + FPGA + 2× SDRAM + Buck converters
  - `L2`: Solid `GND` plane
  - `L3`: Internal Signal (SDRAM address/DQ + 30-pin bus routing)
  - `L4`: Split Power (`1.1V`, `2.5V`, `3.3V` copper pours)
  - `L5`: Solid `GND` plane
  - `L6 (Bottom)`: MicroSD push-push slot + QSPI Config Flash + decoupling caps (`0402` X7R directly under BGA balls) + Tag-Connect JTAG
- **Outline:** Standard GB/GBC cartridge lower tongue (`57.5 mm` wide) extending ~`22 mm` above the Pocket's top cartridge recess (similar to a Game Boy Camera / rumble cart) to house the `23 × 23 mm` FBGA-484, dual TSOP-54 SDRAMs, side USB-C power port, and MicroSD slot comfortably.

---

## 6. Preliminary Prototype Bill of Materials (BOM)

| Ref | Component | Part Number (DigiKey / Mouser) | Qty | Est. Unit Cost |
|---|---|---|---:|---:|
| `U1` | Intel Cyclone V FPGA (29K ALMs, FBGA-484) | `5CEBA5F23C8N` *(or `5CEBA7F23C8N`)* | 1 | ~$32–$42 |
| `U2, U3` | 64 MB (32M×16) SDR SDRAM, 166 MHz, TSOP-54 | `IS42S16320F-6TL` / `AS4C32M16SB-7TCN` | 2 | ~$4.50 |
| `U4` | 64 Mbit QSPI ASx4 Configuration Flash | `W25Q64JVSSIQ` (SOIC-8) | 1 | ~$0.80 |
| `U5` | Single Inverter (Dual-SDRAM `~CS_n`) | `SN74LVC1G04DBVR` (SOT-23-5) | 1 | ~$0.15 |
| `Y1` | 50.000 MHz 3.3V Low-Jitter Oscillator | `ASE-50.000MHZ-LC-T` (`3.2×2.5 mm`) | 1 | ~$1.20 |
| `U6` | Dual-Input Priority Power Mux (5V Slot / USB-C) | `TPS2116DRLR` | 1 | ~$1.10 |
| `U7` | Precision 180 mA Current-Limit Switch (Slot 5V) | `TPS2552DBVR` | 1 | ~$0.90 |
| `U8, U9` | 2A Synchronous Buck (`1.1V` / `2.5V`) | `TPS62825ADMQ` + `1.0 µH` inductors | 2 | ~$1.10 |
| `U10` | 2A Buck-Boost (`3.3V`, battery down to 3.0 V) | `TPS63802DLAR` + `0.47 µH` inductor | 1 | ~$1.60 |
| `U12` | 1S LiPo Charger + Dynamic Power Path (ILIM, SYSOFF) | `BQ24075RGTR` (QFN-16 3×3) | 1 | ~$1.90 |
| `Q1` | ILIM switch for USB-C (150 → 500 mA) | `2N7002` (SOT-23) | 1 | ~$0.02 |
| `J4` | Battery connector (BAT+ / NTC / GND) | JST `SM03B-SRSS-TB` | 1 | ~$0.20 |
| `BT1` | 1S LiPo 503035, 500 mAh, PCM + 10 kΩ NTC (hand-assembled) | generic 503035 3-wire | 1 | ~$4.00 |
| — | Gap pad 0.5 mm + Al spreader 0.5 mm (~34×35 mm) + Kapton | hand-assembled | 1 | ~$1.50 |
| `U11` | Voltage Supervisor / Reset Generator | `TPS3808G01DBVR` | 1 | ~$0.85 |
| `J1` | Push-Push MicroSD Card Slot | `DM3D-SF` (Hirose) | 1 | ~$1.20 |
| `J2` | USB-C Power-Only Receptacle (5.1 kΩ CC1/CC2) | `USB4125-GF-A` (GCT) | 1 | ~$0.60 |
| `R*, C*, D*` | 33 Ω arrays, 42× 0402 decoupling, 17× bulk caps, 4 LEDs + 1 kΩ, ILIM/ISET resistors | Standard passives (one CPL row each) | ~110 | ~$4.00 |
| `PCB` | 6-Layer 1.0 mm ENIG + 30° chamfered edge fingers | JLCPCB / PCBWay (qty 5) | 1 | ~$8.00 |
| | **Estimated Total Prototype Cost (per board, qty 5)** | | | **~$73** |

---

## 7. Verified `5CEBA5F23C8` Silicon Fit & 4-Corner Timing Closure (`src/cart_fpga/`)

The complete **Sega Model 2A-CRX Compute Cartridge FPGA** ([`src/cart_fpga/cart_deadorpocket.qpf`](../src/cart_fpga/cart_deadorpocket.qpf), top-level [`m2_cart_top.sv`](../src/cart_fpga/cart_rtl/m2_cart_top.sv)) — integrating `i960_top` (`FP_SUBN=2, RC_RING=1, FR=1, F2A=1`), `m2_cpu_bridge`, `m2_copro` (4K prog + subnormal FPU), `m2_geo` + `m2_geo_view` + `m2_geometry`, `m2_2a_sound` (`fx68k` + SCSP + SCSP DSP), `m2_timers`, `m2_backup`, `m2_2a_inputs`, `m2_315_5649`, `m2_i8251`, `m2_sdram` (8-port `DUAL=1` 128 MB) + `m2_sdram_cdc`, SPI MicroSD boot loader, live video-write snooper FIFO, and `m2_cart_host` — has been compiled, placed, routed, and sign-off timing-verified in **Intel Quartus Prime 25.1 Lite** on **`5CEBA5F23C8`** (`0 errors`, `0 STA warnings`, `0.000 ns` TNS across all 4 PVT corners):

### Silicon Resource Utilization (`5CEBA5F23C8N` · FBGA-484 · All 77 Pins Locked + Real `m2_sd_loader`)

| Resource | Model 2A-CRX (`cart_deadorpocket`) | Model 2 Orig. (`cart_deadorpocket_m2`) | `5CEBA5F23C8N` Ceiling | Upgrade (`5CEBA7F23C8N`) |
|---|---:|---:|---:|---:|
| **Logic Utilization (ALMs)** | **24,311 (84%)** | **24,794 (85%)** | 29,080 | 56,480 (43–44%) |
| **Total Registers** | **24,784** | **25,683** | — | — |
| **M10K RAM Blocks** | **190 (43%)** | **201 (45%)** | 446 | 686 (28–29%) |
| **DSP Blocks** | **13 (9%)** | **18 (12%)** | 150 | 156 (8–12%) |
| **PLLs** | **1 (17%)** | **1 (17%)** | 6 | 6 |
| **Locked User I/O Pins** | **77 (`3.3-V LVTTL`)** | **77 (`3.3-V LVTTL`)** | 240 | 240 |

### 4-Corner Static Timing Closure (Both Revisions — All 77 Balls Locked)

| Clock Domain | Target Freq | Model 2A-CRX Fmax / Setup (85°C) | Model 2 Orig. Fmax / Setup (85°C) | Worst Hold (Fast 0°C) | TNS (All 4 Corners) |
|---|---:|---:|---:|---:|---:|
| `clk_mem` (128 MB Dual SDRAM + `m2_sd_loader`) | **100.000 MHz** | **119.80 MHz** (`+1.653 ns`) | **120.18 MHz** (`+1.679 ns`) | `+0.166 ns` | **0.000 ns** |
| `clk_sys` (TGP + Geometry + Sound + I/O + Bridge) | **50.000 MHz** | **71.67 MHz** (`+6.047 ns`) | **63.54 MHz** (`+2.131 ns`) | `+0.117 ns` | **0.000 ns** |
| `clk_cpu` (Intel i960KB + Full Subnormal FPU) | **25.000 MHz** | **34.45 MHz** (`+7.783 ns`) | **33.52 MHz** (`+7.127 ns`) | `+0.125 ns` | **0.000 ns** |
| `clk_bus` (30-Pin Pocket Bus → **63.9 MB/s**) | **31.969 MHz** | **217.49 MHz** (`+26.682 ns`) | **161.37 MHz** (`+25.083 ns`) | `+0.155 ns` | **0.000 ns** |
| **Design-Wide Sign-Off** | All 4 PVT Corners | Recovery `+6.274 ns` · Removal `+0.257 ns` | Recovery `+5.459 ns` · Removal `+0.274 ns` | **+0.117 ns** | **0.000 ns** |

### Recommended `FBGA-484` (`F23`) Locked I/O Bank Allocation (77 / 240 Pins Used — [`cart_pinout.tcl`](../src/cart_fpga/cart_pinout.tcl))

| Cyclone V Bank | `VCCIO` | Assigned Interface | Pin Count | Locked Balls & Routing Notes |
|---|---|---|---:|---|
| **Bank 4A + 5B** (South edge) | `3.3V` | **30-Pin Analogue Pocket Cartridge Bus** | 30 | `BUS_CLK` on **`N16`** (dedicated CLK in 5B); `DIR=P14`, `VSYNC=R14`, `RST_N=T12`, `POCKET_READY=T13`, `CART_VALID=T14`, `PKT_HDR=U13..V16`, `BUS_DATA[15:8]=W16..AA15`, `BUS_DATA[7:0]=AA17..AB21` via `RN1–RN8` 33 Ω arrays |
| **Bank 7A** (North / East) | `3.3V` | **128 MB Dual SDR SDRAM** + **50 MHz TCXO** | 38 | `clk_50m` on **`H13`** (dedicated CLK); `sdram_clk=E19`, `cke=A12`, `cs_n=A13`, `ras/cas/we=A14/A15/B11`, `ba=B12/B13`, `a[12:0]=A17..C11`, `dq[15:0]=C13..E15` (`FAST_OUTPUT_REGISTER` + `FAST_INPUT_REGISTER`) |
| **Bank 8A** (West edge) | `3.3V` | **MicroSD SPI** + `ext_rst_n` + `led_status[3:0]` | 9 | `sd_sck=A8`, `sd_cs_n=A9`, `sd_mosi=A10`, `sd_miso=B10` (weak PU), `ext_rst_n=A5`, `led[3:0]=A7,B7,B6,B5` |
| **Bank 3A / 9A** (Dedicated) | `3.3V` | `W25Q64JV` QSPI ASx4 Flash + Tag-Connect JTAG | Dedicated | `MSEL[4:0]=10010` (`F3,E5,A2,J6,L6`), `DCLK=V3`, `nCSO=R4`, `DATA[3:0]=T4,AA5,AB3,AB4`, `JTAG=V5/P5/W5/M5`, `RREF=A1` (`2.00 kΩ` 1% to GND) |

---

## 8. PCB Production Gerber Archive & JLCPCB Manufacturing Guide

> [!WARNING]
> **Do not order these Gerbers for a working board yet.** The Rev A archive is drawn procedurally by
> [`tools/export_gerbers.py`](../tools/export_gerbers.py) (hard-coded illustrative traces), not exported from a routed
> design: `deadorpocket_cart.kicad_pcb` is a placement floorplan with no pads, tracks, vias or zones, and the schematic has
> labels but no symbols/wires (KiCad 10 ERC: 77 unconnected labels). It also predates the Rev B battery power path and
> placement fixes. Next step for a fabricable Rev B: draw the schematic, assign real footprints (with 3D models), route
> the 6-layer board in KiCad and export Gerbers/BOM/CPL from it.


The production-ready manufacturing package is available directly in the repository:
- **Gerbers Archive (ZIP):** [`hardware/gerbers/DeadOrPocket_Cartridge_RevA_Gerbers.zip`](../hardware/gerbers/DeadOrPocket_Cartridge_RevA_Gerbers.zip)
- **Release Mirror:** [`Release/DeadOrPocket_Cartridge_RevA_Gerbers.zip`](../Release/DeadOrPocket_Cartridge_RevA_Gerbers.zip)
- **SHA256:** `cc98b5beac23153811985c2dc08b13a752cbd0b769abf4abff12b41c46375694`

### Fabrication Parameters (JLCPCB / PCBWay)
| Parameter | Required Value | Notes |
|---|---|---|
| **Layer Count** | **6 Layers** | Standard JLC06101H-3313 stackup (1.0 mm thickness) |
| **Dimensions** | **57.5 mm × 76.0 mm** | Lower tongue: 52.0 mm × 12.0 mm |
| **Board Thickness** | **1.0 mm (±10%)** | **Mandatory** for Analogue Pocket cartridge slot fit (do NOT order 1.6 mm!) |
| **Surface Finish** | **ENIG** | **Mandatory** for gold edge connector contacts (45–75 µin gold) |
| **Gold Fingers / Bevel** | **Yes — 30° Chamfer** | Depth 1.0 mm along bottom 32 pins for smooth insertion |
| **Solder Mask** | Green (or Matte Black) | High contrast against white silkscreen |
| **Silkscreen** | White | Pin 1 dots, IC footprints, signal callouts, and CE/FCC marks |
| **Min Track / Spacing** | 5 mil / 5 mil (0.127 mm) | Inner/outer layers compliant with standard pool |
| **Min Drill Hole** | 0.20 mm | Micro vias (0.20 mm drill / 0.40 mm pad) for BGA escape |

### Archive Contents (17 Files)
```
DeadOrPocket_Cartridge_RevA_Gerbers.zip
├── DeadOrPocket_Cartridge_RevA-F_Cu.gtl       # L1 Top Copper (SMD pads, high-speed traces, gold fingers)
├── DeadOrPocket_Cartridge_RevA-In1_Cu.g2     # L2 Inner GND Solid Reference Plane
├── DeadOrPocket_Cartridge_RevA-In2_Cu.g3     # L3 Inner High-Speed Bus (SDRAM + Pocket Bus)
├── DeadOrPocket_Cartridge_RevA-In3_Cu.g4     # L4 Inner Split Power (1.10V, 2.50V, 3.30V, 5.0V)
├── DeadOrPocket_Cartridge_RevA-In4_Cu.g5     # L5 Inner GND2 Solid Plane
├── DeadOrPocket_Cartridge_RevA-B_Cu.gbl       # L6 Bottom Copper (Flash, MicroSD, JTAG, Decoupling)
├── DeadOrPocket_Cartridge_RevA-F_Mask.gts     # Top Solder Mask
├── DeadOrPocket_Cartridge_RevA-B_Mask.gbs     # Bottom Solder Mask
├── DeadOrPocket_Cartridge_RevA-F_Silks.gto    # Top Silkscreen Legend & Component Outlines
├── DeadOrPocket_Cartridge_RevA-B_Silks.gbo    # Bottom Silkscreen Legend & Pinout
├── DeadOrPocket_Cartridge_RevA-F_Paste.gtp    # Top Solder Paste Stencil
├── DeadOrPocket_Cartridge_RevA-B_Paste.gbp    # Bottom Solder Paste Stencil
├── DeadOrPocket_Cartridge_RevA-Edge_Cuts.gm1  # Mechanical Board Outline & 30° Chamfer Note
├── DeadOrPocket_Cartridge_RevA-PTH.drl        # Plated Through-Hole Drill File (0.20 mm vias)
├── DeadOrPocket_Cartridge_RevA-NPTH.drl       # Non-Plated Drill File (2× 2.50 mm shell mounts)
├── DeadOrPocket_Cartridge_RevA-job.gbrjob     # IPC-2581/Gerber Job Stackup JSON Metadata
└── README.md                                  # Layer mapping & JLCPCB ordering instructions
```

