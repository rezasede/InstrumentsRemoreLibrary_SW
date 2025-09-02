import pyvisa
import time
import csv
import os
import threading
from datetime import datetime



def init():
    global rm
    # Initialize VISA resource manager
    rm = pyvisa.ResourceManager()

    # Connect to instruments
    devices = rm.list_resources()


def find_instrument(idn_filters):

    rm = pyvisa.ResourceManager()
    for resource in rm.list_resources():
        try:
            inst = rm.open_resource(resource)
            inst.write_termination = '\n'
            inst.read_termination = '\n'
            idn = inst.query("*IDN?").upper()
            if all(f.upper() in idn for f in idn_filters):
                print(f"Connected to {idn.strip()}")
                return inst
        except Exception as e:
            pass
    print(f"No instrument found matching filters {idn_filters}")
    return None


def find_power_supply():
    return find_instrument(["KEITHLEY", "2230G"])


def find_DMM6500():
    return find_instrument(["KEITHLEY", "DMM6500"])


def find_dc_LOAD():
    return find_instrument(["KEITHLEY", "2380"])  # adjust if different model


  

# Close instruments safely
def close_all(instruments):

    for inst in instruments:
        try:
            if inst is not None:
                # Best practice: disable outputs if supported
                try:
                    if "DMM" not in inst.query("*IDN?").upper():
                        # DMM has no output to disable, skip
                        inst.write("OUTP OFF")  # PSU
                        inst.write("INPUT OFF") # DC Load
                except Exception:
                    pass  # not all instruments accept OUTP/INPUT
                inst.close()

        except Exception as e:
            print(f"Error closing instrument: {e}")
    rm.close()
