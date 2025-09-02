import pyvisa
import time
import csv
import os
import threading
from datetime import datetime


_psu_sequence_threads = {}  # key: (PSU id, channel), value: (thread, stop_event)



# Setup PSU with given parameters
def setup_PSU(PSU, output_mode = "Normal"):

    if(PSU is None):
        print("Power Supply not found.")
        return
    
    PSU.write("*RST")

    if output_mode == "Normal":
        pass
    elif output_mode == "PAR": 
        # Enable Parallel mode: combine CH1 + CH2 for more current.
        # Each channel will be half the total current. should be paralleled in reality.
        PSU.write("OUTP:PARA ON")
    elif output_mode == "SER":
        # Enable Series mode:  combine CH1 + CH2 for higher voltage.
        # Each channel will be half the total voltage. should be seried in reality
        PSU.write("OUTP:SER ON")  




# Set PSU parameters
def set_PSU(PSU, voltage, current, channel):

    if(PSU is None):
        print("Power Supply not found.")
        return
    
    PSU.write(f"INST:NSEL {channel}")   # Select Channel

    # Configure Power Supply
    PSU.write(f"VOLT {voltage}")        # Set voltage
    PSU.write(f"CURR {current}")        # Current limit in Amps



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

        # Select channel
        PSU.write(f"INST:NSEL {channel}")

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
            PSU.write(f"VOLT {voltage}")
            PSU.write(f"CURR {current}")


    t = threading.Thread(target=worker, daemon=True)
    t.start()

    # Save the thread and stop_event for future cancellation
    _psu_sequence_threads[key] = (t, stop_event)
    return t



# Enable load output
def output_PSU(PSU, output):

    if(PSU is None):
        print("Power Supply not found.")
        return
       
    PSU.write(f"OUTP {'ON' if output else 'OFF'}")
