# %%
import pyvisa
import time

import Instruments_LIB as inst
import LOAD_LIB as load
import DMM_LIB as dmm
import PSU_LIB as psu
import SMU_LIB as smu

# %%
inst.init()
inst.scan()          # print every supported instrument on the bus

PSU = inst.find_power_supply()   # any supported PSU  (Keithley, Keysight, Rigol, R&S, Siglent, ...)
DMM = inst.find_DMM()            # any supported DMM  (DMM6500, 34461A, 8846A, XDM1041, ...)
LOAD = inst.find_dc_LOAD()       # any supported DC load  (Keithley 2380, Rigol DL3000, ...)


# %%
psu.setup_PSU(PSU, output_mode = "Normal")
dmm.setup_DMM(DMM, "VOL", "auto", 100, 2)
load.setup_LOAD(LOAD, "CURR") # CURR or VOLT or POW or RES


# %%
# psu.set_PSU(PSU, 0, 3 , 1)
# load.set_LOAD(LOAD, 0.5 , 0.5 , 0.5, 0)

profilePSU = [
    (0, 2, 3),
    (10, 10, 2),
    (20, 15, 1),
]

profileLOAD = [
    (0, 1.0),   # 1A at 0s
    (10, 2.0),   # 2A at 2s
    (20, 0.5),   # 0.5A at 4s
]


psu.output_PSU(PSU, True)
time.sleep(1)
load.output_LOAD(LOAD, True)


psu.set_PSU_sequence(PSU, 1, profilePSU) # set sequence on channel 1

load.set_LOAD_sequence(LOAD, profileLOAD, mode="CURR") # set sequence in constant current mode


# %%
valuesDMM = dmm.mes_DMM(DMM, 100, "data.csv")
# valuesLOAD = load.mes_LOAD(LOAD, 1)

values = load.mes_LOAD_time(LOAD, 30 , file_name="LOAD_run")


# %%
inst.close_all([PSU, DMM, LOAD])
print("All instruments closed.")
