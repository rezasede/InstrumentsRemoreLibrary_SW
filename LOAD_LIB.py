import pyvisa
import time
import csv
import os
import threading
from datetime import datetime


# Keep track of currently running load sequences per load
_dc_load_threads = {}  # key: (LOAD id), value: (thread, stop_event)

#--- Configure DC LOAD ---
def setup_LOAD(LOAD, mode):  # "CURR" for constant current, "VOLT" for constant voltage , "POW" for constant power , "RES" for constant resistance

    if(LOAD is None):
        print("DC LOAD not found.")
        return
    
    # Reset and clear
    LOAD.write("*RST")
    LOAD.write("*CLS")

    # Set timeout
    LOAD.timeout = 1000 

    # --- Configure DC LOAD ---
    LOAD.write(f"FUNC {mode}")  




# Set LOAD parameters
def set_LOAD(LOAD, voltage, current, power, res):
    
    if(LOAD is None):
        print("DC LOAD not found.")
        return

    # Set current or voltage based on mode
    LOAD.write(f"CURR {current}")  # Set current in Amps
    LOAD.write(f"VOLT {voltage}")  # Set voltage in Volts
    LOAD.write(f"POW {power}")   # Set power in Watts
    LOAD.write(f"RES {res}")  # Set resistance in Ohms


def set_LOAD_sequence(LOAD, sequence, mode="CURR", time_column=0, value_column=1):

    global _dc_load_threads
    key = id(LOAD)

    # Stop previous sequence
    if key in _dc_load_threads:
        old_thread, stop_event = _dc_load_threads[key]
        stop_event.set()
        old_thread.join()

    stop_event = threading.Event()

    def worker():
        if LOAD is None:
            print("DC Load not found.")
            return

        # Set mode
        LOAD.write(f":FUNC {mode}")

        start_time = time.time()
        for row in sequence:
            if stop_event.is_set():
                print("Previous DC load sequence stopped.")
                break

            target_time = row[time_column]
            value = row[value_column]

            # Wait until target time
            now = time.time() - start_time
            if target_time > now:
                time.sleep(target_time - now)

            # Apply the value
            if mode == "CURR":
                LOAD.write(f":CURR {value}")
            elif mode == "VOLT":
                LOAD.write(f":VOLT {value}")
            elif mode == "POW":
                LOAD.write(f":POW {value}")
            elif mode == "RES":
                LOAD.write(f":RES {value}")


    t = threading.Thread(target=worker, daemon=True)
    t.start()

    # Save thread and stop_event
    _dc_load_threads[key] = (t, stop_event)
    return t



# Enable/disable LOAD output
def output_LOAD(LOAD, output):

    if(LOAD is None):
        print("DC LOAD not found.")
        return

    LOAD.write(f"INPUT {'ON' if output else 'OFF'}")



# Meassurement values from LOAD
def mes_LOAD(LOAD, buffer_size, file_name=None):

    if LOAD is None:
        print("DC LOAD not found.")
        return []

    # Check mode of LOAD
    mode = LOAD.query(":FUNCtion?")

    # --- Acquire samples ---
    values = []
    for _ in range(buffer_size):
        voltage = float(LOAD.query("MEAS:VOLT?"))
        current = float(LOAD.query("MEAS:CURR?"))
        power = float(LOAD.query("MEAS:POW?"))
        values.append((voltage, current, power))
        time.sleep(0.01)

    # --- Save Values to CSV if file_name is provided ---
    if file_name:
        csv_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            f"{file_name}_{datetime.now().strftime('%Y.%m.%d_%H.%M.%S')}.csv"
        )
        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["Voltage(V)", "Current(A)", "Power(W)"])
            writer.writerows(values)

    return values





def mes_LOAD_time(LOAD, duration_s, file_name=None, sample_interval=None):

    if LOAD is None:
        print("DC LOAD not found.")
        return []

    # Check mode of LOAD
    mode = LOAD.query(":FUNCtion?")

    # Use minimal delay if sample_interval not specified
    if sample_interval is None:
        sample_interval = 0.001

    values = []
    start_time = time.time()
    while (time.time() - start_time) < duration_s:
        voltage = float(LOAD.query("MEAS:VOLT?"))
        current = float(LOAD.query("MEAS:CURR?"))
        power = float(LOAD.query("MEAS:POW?"))
        values.append((voltage, current, power))
        time.sleep(sample_interval)

    if file_name:
        # Define output folder
        output_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Output Data")
        os.makedirs(output_folder, exist_ok=True)  # Create folder if it doesn't exist

        # Full CSV path
        csv_file = os.path.join(
            output_folder,
            f"{file_name}_{datetime.now().strftime('%Y.%m.%d_%H.%M.%S')}.csv"
        )

        # Write CSV
        with open(csv_file, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["Voltage(V)", "Current(A)", "Power(W)"])
            writer.writerows(values)


    return values
