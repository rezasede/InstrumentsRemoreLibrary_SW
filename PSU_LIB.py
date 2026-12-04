import pyvisa
import time
import csv
import os
import re
import threading
from datetime import datetime

import Instruments_LIB as _inst


_psu_sequence_threads = {}  # key: (PSU id, channel), value: (thread, stop_event)

_NUMBER = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


# =============================================================================
#  Command dialects (picked automatically from the instrument's *IDN?)
#
#   SCPI_PSU          Keithley 22xx/2260B/2280S, Keysight E36xx, Tektronix PWS,
#                     R&S HMC/HMP/NG*, OWON SPE/SPM, GW Instek PSW/PSB, ITECH, B&K ...
#                     (multi-channel: INST:NSEL n)
#   SCPI_PSU_CHANLIST Keysight N6700 modular systems        (VOLT v,(@ch))
#   SCPI_PSU_INSTCH   Rigol DP700/DP800/DP900, OWON ODP, UNI-T UDP  (:SOURn:VOLT, :OUTP CHn,ON)
#   SIGLENT_PSU       Siglent SPD series                     (CHn:VOLT, OUTP CHn,ON)
#   GPD_PSU           GW Instek GPD series                   (VSETn:, ISETn:, OUT1)
#   TTI_PSU           Aim-TTi CPX/QL/MX/PL series            (Vn, In, OPn)
# =============================================================================

def _info(PSU):
    return _inst.get_info(PSU) or {}


def _dialect(PSU):
    # Default to the Keithley/SCPI behaviour for instruments opened without the library
    return _info(PSU).get("dialect", "SCPI_PSU")


def _channels(PSU):
    return _info(PSU).get("channels", 1)


def _num(text):
    m = _NUMBER.search(text)
    return float(m.group()) if m else float("nan")


def _select_channel(PSU, channel):
    # Only multi-channel SCPI supplies (2220, 2230, 2231A, E3631, HMP, ...) understand INST:NSEL
    if _dialect(PSU) == "SCPI_PSU" and _channels(PSU) > 1:
        PSU.write(f"INST:NSEL {channel}")


def _write_VI(PSU, channel, voltage, current):
    d = _dialect(PSU)
    if d == "SCPI_PSU_CHANLIST":
        PSU.write(f"VOLT {voltage},(@{channel})")
        PSU.write(f"CURR {current},(@{channel})")
    elif d == "SCPI_PSU_INSTCH":
        PSU.write(f":SOUR{channel}:VOLT {voltage}")
        PSU.write(f":SOUR{channel}:CURR {current}")
    elif d == "SIGLENT_PSU":
        PSU.write(f"CH{channel}:VOLT {voltage}")
        PSU.write(f"CH{channel}:CURR {current}")
    elif d == "GPD_PSU":
        PSU.write(f"VSET{channel}:{voltage}")
        PSU.write(f"ISET{channel}:{current}")
    elif d == "TTI_PSU":
        PSU.write(f"V{channel} {voltage}")
        PSU.write(f"I{channel} {current}")
    else:  # SCPI_PSU
        _select_channel(PSU, channel)
        PSU.write(f"VOLT {voltage}")        # Set voltage
        PSU.write(f"CURR {current}")        # Current limit in Amps


def _write_output(PSU, channel, on):
    d = _dialect(PSU)
    s = "ON" if on else "OFF"
    if d == "SCPI_PSU_CHANLIST":
        PSU.write(f"OUTP {s},(@{channel})")
    elif d == "SCPI_PSU_INSTCH":
        PSU.write(f":OUTP CH{channel},{s}")
    elif d == "SIGLENT_PSU":
        PSU.write(f"OUTP CH{channel},{s}")
    elif d == "GPD_PSU":
        PSU.write(f"OUT{1 if on else 0}")        # GPD switches all outputs together
    elif d == "TTI_PSU":
        PSU.write(f"OP{channel} {1 if on else 0}")
    else:  # SCPI_PSU
        _select_channel(PSU, channel)
        PSU.write(f"OUTP {s}")


# Setup PSU with given parameters
def setup_PSU(PSU, output_mode = "Normal"):

    if(PSU is None):
        print("Power Supply not found.")
        return

    try:
        PSU.write("*RST")
    except Exception:
        pass

    if output_mode == "Normal":
        return

    info = _info(PSU)
    if info.get("vendor") != "Keithley" or _channels(PSU) < 2 or _dialect(PSU) != "SCPI_PSU":
        print("Parallel/series mode is only supported on multi-channel Keithley supplies "
              "(2220/2230/2231A). Ignored.")
        return

    if output_mode == "PAR":
        # Enable Parallel mode: combine CH1 + CH2 for more current.
        # Each channel will be half the total current. should be paralleled in reality.
        PSU.write("OUTP:PARA ON")
    elif output_mode == "SER":
        # Enable Series mode:  combine CH1 + CH2 for higher voltage.
        # Each channel will be half the total voltage. should be seried in reality
        PSU.write("OUTP:SER ON")




# Set PSU parameters
def set_PSU(PSU, voltage, current, channel=1):

    if(PSU is None):
        print("Power Supply not found.")
        return

    _write_VI(PSU, channel, voltage, current)



def set_PSU_sequence(PSU, channel, sequence, time_column=0, volt_column=1, curr_column=2):

    global _psu_sequence_threads

    # Stop any previous sequence for this PSU+channel
    key = (id(PSU), channel)
    if key in _psu_sequence_threads:
        old_thread, stop_event = _psu_sequence_threads[key]
        stop_event.set()  # signal the thread to stop
        old_thread.join()  # wait for it to finish

    stop_event = threading.Event()

    def worker():
        if PSU is None:
            print("Power Supply not found.")
            return

        start_time = time.time()

        for row in sequence:
            if stop_event.is_set():
                print("Previous PSU sequence stopped.")
                break

            target_time = row[time_column]
            voltage = row[volt_column]
            current = row[curr_column]

            # Wait until the target time
            now = time.time() - start_time
            if target_time > now:
                time.sleep(target_time - now)

            # Set voltage and current
            _write_VI(PSU, channel, voltage, current)


    t = threading.Thread(target=worker, daemon=True)
    t.start()

    # Save the thread and stop_event for future cancellation
    _psu_sequence_threads[key] = (t, stop_event)
    return t



# Enable/disable PSU output. channel=None switches every channel.
def output_PSU(PSU, output, channel=None):

    if(PSU is None):
        print("Power Supply not found.")
        return

    if channel is not None:
        _write_output(PSU, channel, output)
        return

    if _dialect(PSU) == "SCPI_PSU":
        if not output and _channels(PSU) > 1:
            for ch in range(1, _channels(PSU) + 1):   # make sure every channel is off
                _write_output(PSU, ch, False)
        PSU.write(f"OUTP {'ON' if output else 'OFF'}")
    elif _dialect(PSU) == "GPD_PSU":
        _write_output(PSU, 1, output)
    else:
        for ch in range(1, _channels(PSU) + 1):
            _write_output(PSU, ch, output)



# Read back the actual output voltage and current of a channel -> (V, I)
def mes_PSU(PSU, channel=1):

    if(PSU is None):
        print("Power Supply not found.")
        return None

    d = _dialect(PSU)
    if d == "SCPI_PSU_CHANLIST":
        v = PSU.query(f"MEAS:VOLT? (@{channel})")
        i = PSU.query(f"MEAS:CURR? (@{channel})")
    elif d == "SCPI_PSU_INSTCH":
        v = PSU.query(f":MEAS:VOLT? CH{channel}")
        i = PSU.query(f":MEAS:CURR? CH{channel}")
    elif d == "SIGLENT_PSU":
        v = PSU.query(f"MEAS:VOLT? CH{channel}")
        i = PSU.query(f"MEAS:CURR? CH{channel}")
    elif d == "GPD_PSU":
        v = PSU.query(f"VOUT{channel}?")
        i = PSU.query(f"IOUT{channel}?")
    elif d == "TTI_PSU":
        v = PSU.query(f"V{channel}O?")      # answers like "V1 5.000"
        i = PSU.query(f"I{channel}O?")
        v, i = v.split()[-1], i.split()[-1]  # drop the "V1"/"I1" prefix, keep the value
    else:  # SCPI_PSU
        _select_channel(PSU, channel)
        v = PSU.query("MEAS:VOLT?")
        i = PSU.query("MEAS:CURR?")
    return _num(v), _num(i)
