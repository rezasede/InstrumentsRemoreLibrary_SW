import pyvisa
import time
import csv
import os
import re
import threading
from datetime import datetime

import Instruments_LIB as _inst


# =============================================================================
#  Command dialects (picked automatically from the instrument's *IDN?)
#
#   SCPI_DMM_TTI      Keithley DMM6500 / DMM7510 / DMM7512 / DAQ6510  (buffered readings)
#   SCPI_DMM          Standard SCPI multimeters: Keithley 2000/2010/27xx, Keysight 344xx,
#                     Fluke 8845/8846/8558/8588, Siglent SDM, Rigol DM858, R&S HMC8012,
#                     Tektronix DMM4040/4050, GW Instek GDM, UNI-T ...
#   RIGOL_DMM         Rigol DM3058 / DM3068
#   OWON_DMM          OWON XDM series
#   FLUKE_DMM_LEGACY  Fluke 45 / 8808A command set (also Tektronix DMM4020)
# =============================================================================

# measurement_type -> (SCPI function name, short sense node)
#   VOL  : DC voltage        VAC : AC voltage
#   CUR  : DC current        CAC : AC current
#   RES  : 2-wire resistance FRES: 4-wire resistance
_FUNCTIONS = {
    "VOL":  ("VOLT:DC", "VOLT"),
    "VAC":  ("VOLT:AC", "VOLT:AC"),
    "CUR":  ("CURR:DC", "CURR"),
    "CAC":  ("CURR:AC", "CURR:AC"),
    "RES":  ("RES",     "RES"),
    "FRES": ("FRES",    "FRES"),
}

# Fluke 45 style mnemonics
_FLUKE_FUNC = {"VOL": "VDC", "VAC": "VAC", "CUR": "ADC", "CAC": "AAC", "RES": "OHMS", "FRES": "FOHMS"}

_NUMBER = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")

# Last measurement type configured per DMM (needed by dialects that read with MEAS:<func>?)
_dmm_state = {}


def _dialect(DMM):
    info = _inst.get_info(DMM) or {}
    # Default to the Keithley DMM6500 command set, as before
    return info.get("dialect", "SCPI_DMM_TTI")


def _rate(nplc):
    # NPLC -> Fast / Middle / Slow for meters that only offer three speeds
    return "F" if nplc < 1 else ("M" if nplc < 10 else "S")


# Setup DMM for measurements
def setup_DMM(DMM, measurement_type, range, buffer_size, nplc):

    if(DMM is None):
        print("DMM not found.")
        return

    if measurement_type not in _FUNCTIONS:
        raise ValueError(f"Unsupported measurement type. Use one of {list(_FUNCTIONS)}.")

    func, node = _FUNCTIONS[measurement_type]
    dialect = _dialect(DMM)
    ac = measurement_type in ("VAC", "CAC")
    _dmm_state[id(DMM)] = {"type": measurement_type, "range": range}

    # Reset and clear
    DMM.write("*RST")
    DMM.write("*CLS")

    # Set timeout
    DMM.timeout = 30000  # 30 seconds

    if dialect == "SCPI_DMM_TTI":
        DMM.write(f"SENS:FUNC '{func}'")
        if not ac:                                     # NPLC/autozero are DC-only
            DMM.write(f"SENS:{node}:NPLC {nplc}")
            DMM.write(f"SENS:{node}:AZER ON")
        if range != "auto":
            DMM.write(f"SENS:{node}:RANG {range}")
        else:
            DMM.write(f"SENS:{node}:RANG:AUTO ON")

        # --- Create and Configure the Buffer ---
        DMM.write(f'TRACe:MAKE "my_buffer", {max(int(buffer_size), 10)}')
        DMM.write('TRACe:CLE "my_buffer"')

    elif dialect == "SCPI_DMM":
        DMM.write(f"CONF:{func}")
        if not ac:
            DMM.write(f"SENS:{func}:NPLC {nplc}")
        if range != "auto":
            DMM.write(f"SENS:{func}:RANG {range}")
        else:
            DMM.write(f"SENS:{func}:RANG:AUTO ON")
        try:
            DMM.write("FORM:ELEM READ")   # reading only (Keithley 2000/2010/27xx)
        except Exception:
            pass

    elif dialect == "RIGOL_DMM":
        DMM.write(f":FUNC:{func}")
        if not ac:
            DMM.write(f":RATE:{func} {_rate(nplc)}")
        if range != "auto":
            DMM.write(f":{func}:RANG {range}")
        else:
            DMM.write(f":{func}:RANG:AUTO ON")

    elif dialect == "OWON_DMM":
        DMM.write(f"CONF:{func} {'AUTO' if range == 'auto' else range}")
        DMM.write(f"RATE {_rate(nplc)}")

    elif dialect == "FLUKE_DMM_LEGACY":
        DMM.write(_FLUKE_FUNC[measurement_type])
        DMM.write("AUTO" if range == "auto" else f"RANGE {range}")
        DMM.write(f"RATE {_rate(nplc)}")


def _save_csv(values, file_name):
    output_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Output Data")
    os.makedirs(output_folder, exist_ok=True)  # Create folder if it doesn't exist

    csv_file = os.path.join(
        output_folder,
        f"{file_name}_{datetime.now().strftime('%Y.%m.%d_%H.%M.%S')}.csv"
    )
    with open(csv_file, 'w', newline='') as f:
        writer = csv.writer(f)
        for val in values:
            writer.writerow([val])
    return csv_file


def _parse_reading(text):
    # Some meters answer "+1.234567E+00VDC" or "1.234 VDC": keep the first number
    m = _NUMBER.search(text)
    return float(m.group()) if m else float("nan")


def _read_one(DMM):
    dialect = _dialect(DMM)
    if dialect == "FLUKE_DMM_LEGACY":
        return _parse_reading(DMM.query("MEAS1?"))
    if dialect == "OWON_DMM":
        return _parse_reading(DMM.query("MEAS1?"))
    if dialect == "RIGOL_DMM":
        state = _dmm_state.get(id(DMM), {"type": "VOL", "range": "auto"})
        func = _FUNCTIONS[state["type"]][0]
        rng = "" if state["range"] == "auto" else f" {state['range']}"
        return _parse_reading(DMM.query(f":MEAS:{func}?{rng}"))
    return _parse_reading(DMM.query("READ?"))


# Meassurement values from DMM in a buffer
def mes_DMM(DMM, buffer_size, file_name=None):

    if DMM is None:
        print("DMM not found.")
        return []

    if _dialect(DMM) == "SCPI_DMM_TTI":
        # --- Trigger and Sample Configuration ---
        DMM.write(f'COUN {buffer_size}')
        DMM.write('TRACe:TRIG "my_buffer"')

        # --- Getting samples ---
        data_str = DMM.query(f'TRAC:DATA? 1,{buffer_size},"my_buffer",READ')
        values = [float(v) for v in data_str.split(',')]
    else:
        # All other meters: take the readings one by one
        values = [_read_one(DMM) for _ in range(buffer_size)]

    # --- Save Values to CSV if file_name is provided ---
    if file_name:
        _save_csv(values, file_name)

    return values


# Take a single reading
def read_DMM(DMM):

    if DMM is None:
        print("DMM not found.")
        return None

    return _read_one(DMM)
