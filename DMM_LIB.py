import pyvisa
import time
import csv
import os
import threading
from datetime import datetime




# Setup DMM for measurements
def setup_DMM(DMM, measurement_type ,range ,buffer_size, nplc):

    if(DMM is None):
        print("DMM not found.")
        return
    
    # Reset and clear
    DMM.write("*RST")
    DMM.write("*CLS")

    # Set timeout
    DMM.timeout = 30000  # 30 seconds

    # --- Configure DC Voltage Measurement ---
    if measurement_type == "VOL":
        DMM.write("SENS:FUNC 'VOLT:DC'")
        DMM.write(f"SENS:VOLT:NPLC {nplc}")
        DMM.write("SENS:VOLT:AZER ON")
        if range != "auto":
            DMM.write(f"SENS:VOLT:RANG {range}")
    elif measurement_type == "CUR":
        DMM.write("SENS:FUNC 'CURR:DC'")
        DMM.write(f"SENS:CUR:NPLC {nplc}")
        DMM.write("SENS:CUR:AZER ON")
        if range != "auto":
            DMM.write(f"SENS:CURR:RANG {range}")
    elif measurement_type == "RES":
        DMM.write("SENS:FUNC 'RES'")
        DMM.write(f"SENS:RES:NPLC {nplc}")
        DMM.write("SENS:RES:AZER ON")
        if range != "auto":
            DMM.write(f"SENS:RES:RANG {range}")
    else:
        raise print("Unsupported measurement type. Use 'VOL', 'CUR', or 'RES'.")   

    # --- Create and Configure the Buffer ---
    DMM.write(f'TRACe:MAKE "my_buffer", {buffer_size}')
    DMM.write('TRACe:CLE "my_buffer"')





# Meassurement values from DMM in a buffer
def mes_DMM(DMM, buffer_size, file_name=None):

    if DMM is None:
        print("DMM not found.")
        return []

    # --- Trigger and Sample Configuration ---
    DMM.write(f'COUN {buffer_size}') 
    DMM.write('TRACe:TRIG "my_buffer"')

    # --- Getting samples ---
    data_str = DMM.query(f'TRAC:DATA? 1,{buffer_size},"my_buffer",READ')
    values = [float(v) for v in data_str.split(',')]

    # --- Save Values to CSV if file_name is provided ---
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
            for val in values:
                writer.writerow([val])



    return values