import time
import csv
import os
from datetime import datetime

import Instruments_LIB as _inst


# Source measure units are handled with three command sets, picked automatically:
#   SCPI_SMU_LEGACY : 2400, 2401, 2410, 2420, 2425, 2430, 2440
#   SCPI_SMU_TTI    : 2450, 2460, 2461, 2470 (graphical touchscreen SMUs)
#   TSP_SMU         : 2601B ... 2636B, 2651A, 2657A (channels "a", "b", ...)
#   KEYSIGHT_SMU    : Keysight B2901/B2902/B2911/B2912/B2961/B2962 (SCPI, channels 1, 2)


def _dialect(SMU):
    info = _inst.get_info(SMU) or {}
    return info.get("dialect", "SCPI_SMU_TTI")


def _ch(channel):
    # TSP channel name: 1 -> "smua", 2 -> "smub", "a" -> "smua"
    if isinstance(channel, int):
        return "smu" + "abcd"[channel - 1]
    return "smu" + str(channel).lower()


# Setup SMU as a voltage or current source
def setup_SMU(SMU, source="VOLT", level=0, limit=0.01, nplc=1, channel=1):
    """
    source : "VOLT" -> source voltage `level` (V), current limit `limit` (A)
             "CURR" -> source current `level` (A), voltage limit `limit` (V)
    """
    if SMU is None:
        print("SMU not found.")
        return

    source = source.upper()
    if source not in ("VOLT", "CURR"):
        raise ValueError("source must be 'VOLT' or 'CURR'")
    sense = "CURR" if source == "VOLT" else "VOLT"
    dialect = _dialect(SMU)

    SMU.timeout = 10000

    if dialect == "TSP_SMU":
        s = _ch(channel)
        SMU.write(f"{s}.reset()")
        SMU.write(f"{s}.source.func = {s}.OUTPUT_DC{'VOLTS' if source == 'VOLT' else 'AMPS'}")
        if source == "VOLT":
            SMU.write(f"{s}.source.levelv = {level}")
            SMU.write(f"{s}.source.limiti = {limit}")
        else:
            SMU.write(f"{s}.source.leveli = {level}")
            SMU.write(f"{s}.source.limitv = {limit}")
        SMU.write(f"{s}.source.autorangev = {s}.AUTORANGE_ON")
        SMU.write(f"{s}.source.autorangei = {s}.AUTORANGE_ON")
        SMU.write(f"{s}.measure.autorangev = {s}.AUTORANGE_ON")
        SMU.write(f"{s}.measure.autorangei = {s}.AUTORANGE_ON")
        SMU.write(f"{s}.measure.nplc = {nplc}")

    elif dialect == "KEYSIGHT_SMU":
        SMU.write("*RST")
        SMU.write(f":SOUR{channel}:FUNC:MODE {source}")
        SMU.write(f":SOUR{channel}:{source} {level}")
        SMU.write(f":SENS{channel}:{sense}:PROT {limit}")
        SMU.write(f":SENS{channel}:{sense}:NPLC {nplc}")
        SMU.write(f":SENS{channel}:FUNC '{sense}'")

    elif dialect == "SCPI_SMU_LEGACY":
        SMU.write("*RST")
        SMU.write(f":SOUR:FUNC {source}")
        SMU.write(f":SOUR:{source}:MODE FIX")
        SMU.write(f":SOUR:{source}:LEV {level}")
        SMU.write(f':SENS:FUNC "{sense}"')
        SMU.write(f":SENS:{sense}:PROT {limit}")
        SMU.write(f":SENS:{sense}:NPLC {nplc}")
        SMU.write(":FORM:ELEM VOLT,CURR")

    else:  # SCPI_SMU_TTI (2450 / 2460 / 2461 / 2470)
        SMU.write("*RST")
        SMU.write(f":SOUR:FUNC {source}")
        SMU.write(f":SOUR:{source} {level}")
        SMU.write(f":SOUR:{source}:{'ILIM' if source == 'VOLT' else 'VLIM'} {limit}")
        SMU.write(f':SENS:FUNC "{sense}"')
        SMU.write(f":SENS:{sense}:RANG:AUTO ON")
        SMU.write(f":SENS:{sense}:NPLC {nplc}")


# Change the source level without reconfiguring
def set_SMU(SMU, level, source="VOLT", channel=1):

    if SMU is None:
        print("SMU not found.")
        return

    source = source.upper()
    dialect = _dialect(SMU)
    if dialect == "TSP_SMU":
        SMU.write(f"{_ch(channel)}.source.level{'v' if source == 'VOLT' else 'i'} = {level}")
    elif dialect == "KEYSIGHT_SMU":
        SMU.write(f":SOUR{channel}:{source} {level}")
    elif dialect == "SCPI_SMU_LEGACY":
        SMU.write(f":SOUR:{source}:LEV {level}")
    else:
        SMU.write(f":SOUR:{source} {level}")


# Enable/disable SMU output
def output_SMU(SMU, output, channel=1):

    if SMU is None:
        print("SMU not found.")
        return

    if _dialect(SMU) == "TSP_SMU":
        s = _ch(channel)
        SMU.write(f"{s}.source.output = {s}.OUTPUT_{'ON' if output else 'OFF'}")
    elif _dialect(SMU) == "KEYSIGHT_SMU":
        SMU.write(f":OUTP{channel} {'ON' if output else 'OFF'}")
    else:
        SMU.write(f":OUTP {'ON' if output else 'OFF'}")


# Measure voltage and current once -> (voltage, current)
def read_SMU(SMU, channel=1):

    if SMU is None:
        print("SMU not found.")
        return None

    dialect = _dialect(SMU)
    if dialect == "TSP_SMU":
        s = _ch(channel)
        i, v = SMU.query(f"print({s}.measure.iv())").replace("\t", ",").split(",")[:2]
        return float(v), float(i)
    elif dialect == "KEYSIGHT_SMU":
        v = float(SMU.query(f":MEAS:VOLT? (@{channel})"))
        i = float(SMU.query(f":MEAS:CURR? (@{channel})"))
        return v, i
    elif dialect == "SCPI_SMU_LEGACY":
        v, i = SMU.query(":READ?").split(",")[:2]
        return float(v), float(i)
    else:
        v = float(SMU.query(':MEAS:VOLT?'))
        i = float(SMU.query(':MEAS:CURR?'))
        return v, i


# Measure for a given time -> list of (time_s, voltage, current)
def mes_SMU_time(SMU, duration_s, file_name=None, sample_interval=0.01, channel=1):

    if SMU is None:
        print("SMU not found.")
        return []

    values = []
    start_time = time.time()
    while (time.time() - start_time) < duration_s:
        v, i = read_SMU(SMU, channel)
        values.append((round(time.time() - start_time, 4), v, i))
        time.sleep(sample_interval)

    if file_name:
        output_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Output Data")
        os.makedirs(output_folder, exist_ok=True)
        csv_file = os.path.join(
            output_folder,
            f"{file_name}_{datetime.now().strftime('%Y.%m.%d_%H.%M.%S')}.csv"
        )
        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["Time(s)", "Voltage(V)", "Current(A)"])
            writer.writerows(values)

    return values


# Sweep the source and measure at each point -> list of (source_level, voltage, current)
def sweep_SMU(SMU, start, stop, points, source="VOLT", delay=0.05, channel=1, file_name=None):

    if SMU is None:
        print("SMU not found.")
        return []

    step = (stop - start) / (points - 1) if points > 1 else 0
    values = []
    for n in range(points):
        level = start + n * step
        set_SMU(SMU, level, source, channel)
        time.sleep(delay)
        v, i = read_SMU(SMU, channel)
        values.append((level, v, i))

    if file_name:
        output_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Output Data")
        os.makedirs(output_folder, exist_ok=True)
        csv_file = os.path.join(
            output_folder,
            f"{file_name}_{datetime.now().strftime('%Y.%m.%d_%H.%M.%S')}.csv"
        )
        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["Source", "Voltage(V)", "Current(A)"])
            writer.writerows(values)

    return values
