# Instruments Remote Library

A small Python library for controlling **bench instruments from many vendors** over VISA
(USB, GPIB, LAN or RS-232). It finds the instruments on the bus, works out the vendor and
model from `*IDN?`, and sends each one the right commands. You don't need to type a VISA
address or remember which command set your supply or multimeter uses.

Power supplies, multimeters, electronic loads and source measure units from
**Keithley, Keysight/Agilent, Tektronix, Rohde & Schwarz, Fluke, Rigol, OWON, Siglent, GW Instek,
B&K Precision, ITECH, UNI-T and Aim-TTi** work with the same few functions.

```python
import Instruments_LIB as inst
import PSU_LIB as psu

inst.init()
PSU = inst.find_power_supply()      # first supported power supply found, any vendor
psu.setup_PSU(PSU)
psu.set_PSU(PSU, voltage=5, current=1, channel=1)
psu.output_PSU(PSU, True)
print(psu.mes_PSU(PSU, channel=1))  # (5.001, 0.231)
inst.close_all([PSU])
```

The same script runs on a Keithley 2230, a Rigol DP832, a Keysight E3631A or a Siglent SPD3303X.

---

## Features

- **Automatic detection**: scans every VISA resource, reads `*IDN?` and matches vendor + model against a built-in table of 150+ models.
- **One API per instrument type**: `PSU_LIB`, `DMM_LIB`, `LOAD_LIB`, `SMU_LIB`. The library picks the command dialect for the model it found.
- **Timed sequences**: run voltage/current profiles on supplies and loads in background threads while you measure with other instruments.
- **CSV logging**: measurements are saved with a timestamp to `Output Data/`.
- **Safe shutdown**: `close_all()` turns off every output/input (all channels) before closing.
- **Easy to extend**: add a model with one line or one `register_model()` call.

## Supported instruments

> Run `inst.list_supported_models()` to print the full table, or filter it with
> `inst.list_supported_models("PSU", vendor="Rigol")`.

| Vendor | Power supplies (PSU) | Multimeters (DMM) | DC loads (LOAD) | Source measure units (SMU) |
|---|---|---|---|---|
| **Keithley** | 2200, 2220, 2230/2230G, 2231A, 2260B, 2268, 2280S, 2281S, 2290 | DMM6500, DMM7510, DMM7512, DAQ6510, 2000, 2001, 2002, 2010, 2100, 2110, 2700, 2701, 2750 | 2380 series | 2400-2440, 2450, 2460, 2461, 2470, 2600B series (2601B ... 2636B), 2651A, 2657A |
| **Keysight / Agilent** | E3631A, E36311A/12A/13A, E3632A-E3634A, E3640A-E3649A, E36100/E36150, E36231A-E36234A, EDU36311A, N5700, N6700, N8700 | 34401A, 34410A/11A, 34460A, 34461A, 34465A, 34470A, EDU34450A | EL34143A, EL34243A, N3300 | B2901-B2962 (A/B) |
| **Tektronix** | PWS2000, PWS4000 | DMM4020, DMM4040, DMM4050 | | |
| **Rohde & Schwarz / Hameg** | HMC8041/42/43, HMP2020/2030/4030/4040, NGE100B, NGA, NGL, NGM, NGP800, NGU | HMC8012 | | |
| **Fluke** | | 45, 8808A, 8845A, 8846A, 8558A, 8588A | | |
| **Rigol** | DP700, DP800 (DP811, DP813, DP821, DP831, DP832), DP900, DP2031 | DM3058, DM3068, DM858 | DL3000 series | |
| **OWON** | SPE, SPM, SP, P4000, ODP | XDM series (XDM1041, XDM2041, ...) | OEL series | |
| **Siglent** | SPD1000X, SPD3303X/X-E, SPD4000X | SDM3000 series | SDL1000X series | |
| **GW Instek** | GPD-2303S, GPD-3303S/D, GPD-4303S, PSW, PSB-2000, PFR-100 | GDM-8000 series | | |
| **B&K Precision** | 9110, 9129B/9130B/9131B, 9200 series | 5490 series | 8600 series | |
| **ITECH** | IT6000, IT6300 | | IT8000 series | |
| **UNI-T** | UDP3305S, UDP6700 | UT8800, UDM series | UTL8000 series | |
| **Aim-TTi** | CPX400, CPX200, QL-P, MX100/MX180, PL-P, EX-R | | | |

Instruments that are not in the table (oscilloscopes, signal generators, unknown models) are listed as
`not supported` by `scan()` and ignored by the `find_*` functions.

### How it works: command dialects

Vendors use different command sets for the same job, so every table entry points to a *dialect*:

| Type | Dialect | Used by |
|---|---|---|
| PSU | `SCPI_PSU` | Keithley, Keysight E36xx, Tektronix, R&S, OWON, GW Instek PSW/PSB, B&K, ITECH (`INST:NSEL n` on multi-channel) |
| PSU | `SCPI_PSU_CHANLIST` | Keysight N6700 (`VOLT v,(@ch)`) |
| PSU | `SCPI_PSU_INSTCH` | Rigol DP, OWON ODP, UNI-T UDP (`:SOURn:VOLT`, `:OUTP CHn,ON`) |
| PSU | `SIGLENT_PSU` | Siglent SPD (`CHn:VOLT`) |
| PSU | `GPD_PSU` | GW Instek GPD (`VSETn:`, `ISETn:`) |
| PSU | `TTI_PSU` | Aim-TTi (`Vn`, `In`, `OPn`) |
| DMM | `SCPI_DMM_TTI` | Keithley DMM6500 family, buffered readings |
| DMM | `SCPI_DMM` | standard SCPI: Keithley 2000/27xx, Keysight, Fluke 88xx, Siglent, R&S, Tektronix DMM40x0 ... |
| DMM | `RIGOL_DMM` / `OWON_DMM` / `FLUKE_DMM_LEGACY` | Rigol DM3058/3068, OWON XDM, Fluke 45 / 8808A |
| LOAD | `SCPI_LOAD` | Keithley 2380, OWON, ITECH, B&K, UNI-T (`FUNC`, `INPUT ON`) |
| LOAD | `SCPI_LOAD_SOUR` | Rigol DL3000, Siglent SDL, Keysight EL3xxxx (`:SOUR:FUNC`, `:SOUR:INP:STAT`) |
| SMU | `SCPI_SMU_LEGACY` / `SCPI_SMU_TTI` | Keithley 2400-series / 2450-2470 |
| SMU | `TSP_SMU` | Keithley 2600 series (Lua commands, channels `a`, `b`) |
| SMU | `KEYSIGHT_SMU` | Keysight B2900 series |

> **Hardware testing:** the library was written around the Keithley 2230G, DMM6500 and 2380.
> For every other model the commands follow the vendor's programming manual and were checked against a
> simulated VISA bus, not against the physical instrument. If a model misbehaves, open an issue with the
> `*IDN?` string and the command that failed, or fix the dialect (usually one line) and send a pull request.

> **Your model isn't listed?** Add it at run time:
> ```python
> inst.register_model("Rigol", "DP932", "PSU", "SCPI_PSU_INSTCH", channels=3)
> inst.register_model("Acme", "PS100", "PSU", "SCPI_PSU", 1, vendor_aliases=["ACME"])
> ```
> or add a line to `_MODELS` in [`Instruments_LIB.py`](Instruments_LIB.py).
> The model prefix is compared with the start of the model field returned by `*IDN?`; the longest match wins.

---

## Installation

1. Install a VISA backend, either
   - **NI-VISA** or **Keysight IO Libraries** (recommended on Windows, needed for GPIB), or
   - the pure Python backend `pyvisa-py` (USB / LAN / serial, no driver install).
2. Install the Python packages:

```powershell
pip install -r requirements.txt
```

3. Connect the instruments and check that they are visible:

```python
import Instruments_LIB as inst
inst.init()            # or inst.init("@py") to use pyvisa-py
inst.scan()
```

```
  [PSU ]  USB0::0x1AB1::0x0E11::DP8A000001::INSTR    Rigol DP832A  (DP832 / DP832A Power Supply)
  [DMM ]  USB0::0x2A8D::0x1401::MY5000::INSTR        Keysight 34461A  (Truevolt / 344xx Digital Multimeter)
  [LOAD]  USB0::0x05E6::0x2380::802000::INSTR        Keithley 2380-500-15  (Series 2380 DC Electronic Load)
  [SMU ]  GPIB0::24::INSTR                           Keithley 2400  (2400 SourceMeter)
  [----]  USB0::0x0699::0x0529::C0000::INSTR         not supported: TEKTRONIX,MSO54,C0000,FV:1
```

---

## Project layout

```
Instruments_LIB.py   vendor/model table, discovery, identification, connection, safe shutdown
PSU_LIB.py           DC power supplies
DMM_LIB.py           multimeters / DAQ
LOAD_LIB.py          electronic DC loads
SMU_LIB.py           source measure units
Main.py              example test: PSU + DMM + DC load running profiles
Output Data/         CSV files written by the measurement functions
```

---

## Usage

### Connecting

Each `find_*` function scans the bus and returns an open pyvisa resource, or `None`
if no matching instrument is found. All of them take the same optional arguments:

| Argument | Meaning |
|---|---|
| `vendor` | only accept this vendor, e.g. `"Rigol"`, `"Keysight"`, `"Rohde"` |
| `model` | only accept this model, e.g. `"DP832"` or `"34461"` |
| `resource` | skip the scan and use this VISA address |
| `index` | when several instruments of the same type are connected, pick the n-th one (0, 1, ...) |

```python
PSU  = inst.find_power_supply()                              # any supported PSU
PSU2 = inst.find_power_supply(vendor="Rigol", index=1)       # second Rigol supply
DMM  = inst.find_DMM(model="34461")
SMU  = inst.find_SMU(vendor="Keithley", model="2636")
LOAD = inst.find_dc_LOAD(resource="TCPIP0::192.168.1.50::inst0::INSTR")

# or connect to everything at once
devices = inst.connect_all()                 # {"PSU": [...], "DMM": [...], "LOAD": [...], "SMU": [...]}

inst.get_info(SMU)    # {'vendor': 'Keithley', 'model': '2636B', 'category': 'SMU', 'dialect': 'TSP_SMU', 'channels': 2, ...}
```

`find_DMM6500()` and `find_instrument(["KEITHLEY", "..."])` still work, so older scripts keep running.

### Power supply (`PSU_LIB`)

```python
psu.setup_PSU(PSU)                           # reset; output_mode="PAR"/"SER" on multi-channel Keithley only
psu.set_PSU(PSU, voltage=12, current=0.5, channel=1)
psu.output_PSU(PSU, True)                    # all channels; pass channel=2 for one channel
v, i = psu.mes_PSU(PSU, channel=1)

# Timed profile in a background thread: (time_s, voltage, current)
profile = [(0, 2, 3), (10, 10, 2), (20, 15, 1)]
psu.set_PSU_sequence(PSU, 1, profile)
```

On single-channel supplies the `channel` argument is ignored. GW Instek GPD supplies switch all outputs together.

### Multimeter (`DMM_LIB`)

```python
# measurement_type: "VOL", "VAC", "CUR", "CAC", "RES", "FRES"
dmm.setup_DMM(DMM, "VOL", "auto", 100, 2)    # type, range, buffer size, NPLC
values = dmm.mes_DMM(DMM, 100, "data")       # 100 readings -> Output Data/data_<timestamp>.csv
single = dmm.read_DMM(DMM)
```

Meters that only have three speeds (Rigol DM3058/3068, OWON XDM, Fluke 45) map NPLC to Fast (<1), Middle (<10) or Slow.

### Electronic DC load (`LOAD_LIB`)

```python
load.setup_LOAD(LOAD, "CURR")                # "CURR", "VOLT", "POW" or "RES"
load.output_LOAD(LOAD, True)

profile = [(0, 1.0), (10, 2.0), (20, 0.5)]   # (time_s, value)
load.set_LOAD_sequence(LOAD, profile, mode="CURR")

values = load.mes_LOAD_time(LOAD, 30, file_name="LOAD_run")   # [(V, I, P), ...] for 30 s
```

### Source measure unit (`SMU_LIB`)

```python
smu.setup_SMU(SMU, source="VOLT", level=0, limit=0.01, nplc=1)   # source V, limit I to 10 mA
smu.output_SMU(SMU, True)

v, i = smu.read_SMU(SMU)
iv = smu.sweep_SMU(SMU, 0, 5, 51, file_name="diode_IV")         # [(set, V, I), ...]
log = smu.mes_SMU_time(SMU, 10, file_name="leakage")            # [(t, V, I), ...]

# Dual-channel instruments (Keithley 2600B, Keysight B2902): channel=1/2 (or "a"/"b" on TSP)
smu.setup_SMU(SMU, "CURR", 1e-3, 5, channel=2)
```

### Closing

```python
inst.close_all([PSU, DMM, LOAD, SMU])
```

This turns off the supply outputs (every channel), the load input and the SMU outputs,
then closes every connection and the resource manager.

---

## Example: power supply + DC load + DMM

[`Main.py`](Main.py) is a full test. The power supply and the DC load each run a
20-second profile at the same time, the DMM takes 100 voltage readings, and the load
logs V/I/P for 30 seconds. Then everything is turned off. It is split into `# %%` cells
so you can run it step by step in VS Code or Spyder.

```powershell
python Main.py
```

---

## Notes and troubleshooting

- **Nothing is found**: check that the instrument shows up in NI MAX / Keysight Connection Expert. Some instruments need a setting: the Keithley 2450 must be in **SCPI** mode (not TSP), and many LAN/USB instruments need the interface enabled in their menu.
- **Scan is slow**: each resource that doesn't answer (unused COM ports, instruments that are off) waits for `SCAN_TIMEOUT_MS` (default 2 s). Lower it in `Instruments_LIB.py`, or pass `resource=` to skip the scan.
- **Serial (RS-232) instruments**: set the baud rate on the instrument to what your VISA port uses, and turn on line-feed termination.
- **Remote mode**: ITECH and B&K Precision instruments are put in remote mode (`SYST:REM`) automatically when connected.
- **Sequences** run in daemon threads. Starting a new sequence on the same instrument (and channel) stops the old one first.
- Outputs are **not** turned off if the script crashes before `close_all()`. Wrap long tests in `try/finally` when the hardware matters.
