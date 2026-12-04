import pyvisa
import re


# =============================================================================
#  Vendors
# =============================================================================
#  The first field of the *IDN? answer is matched against these names
#  (case-insensitive, "contains"). Add an alias here if your instrument reports
#  its manufacturer differently.

VENDORS = {
    "Keithley":        ["KEITHLEY"],
    "Keysight":        ["KEYSIGHT", "AGILENT", "HEWLETT-PACKARD", "HEWLETT PACKARD"],
    "Tektronix":       ["TEKTRONIX"],
    "Rohde & Schwarz": ["ROHDE", "HAMEG"],
    "Fluke":           ["FLUKE"],
    "Rigol":           ["RIGOL"],
    "OWON":            ["OWON", "LILLIPUT"],
    "Siglent":         ["SIGLENT"],
    "GW Instek":       ["GW INSTEK", "GWINSTEK", "GW-INSTEK", "GOOD WILL"],
    "B&K Precision":   ["B&K", "BK PRECISION", "B+K"],
    "ITECH":           ["ITECH"],
    "UNI-T":           ["UNI-T", "UNI-TREND", "UNIT-T"],
    "Aim-TTi":         ["THURLBY", "TTI", "AIM-TTI", "AIM TTI"],
}


# =============================================================================
#  Supported models
# =============================================================================
#
#  (vendor, model prefix, category, dialect, channels, description)
#
#  The model prefix is compared with the start of the model field of *IDN?
#  ("E36312A" matches "E3631", "DP832A" matches "DP832"). The longest matching
#  prefix of that vendor wins, so "E3646" beats "E364".
#
#  category : PSU  - DC power supply           -> PSU_LIB
#             DMM  - Digital multimeter / DAQ   -> DMM_LIB
#             LOAD - Electronic DC load         -> LOAD_LIB
#             SMU  - Source measure unit        -> SMU_LIB
#  dialect  : the command set used for the model (see the *_LIB modules)
#  channels : number of output channels
#
#  Add your own with register_model(...) or by adding a line below.

_MODELS = [
    # ========================= Keithley =========================
    ("Keithley", "2200",    "PSU",  "SCPI_PSU", 1, "Series 2200 DC Power Supply"),
    ("Keithley", "2220",    "PSU",  "SCPI_PSU", 2, "Series 2220 Dual-Channel DC Power Supply"),
    ("Keithley", "2230",    "PSU",  "SCPI_PSU", 3, "Series 2230 Triple-Channel DC Power Supply"),
    ("Keithley", "2231",    "PSU",  "SCPI_PSU", 3, "2231A Triple-Channel DC Power Supply"),
    ("Keithley", "2260",    "PSU",  "SCPI_PSU", 1, "Series 2260B DC Power Supply"),
    ("Keithley", "2268",    "PSU",  "SCPI_PSU", 1, "Series 2268 DC Power Supply"),
    ("Keithley", "2280",    "PSU",  "SCPI_PSU", 1, "Series 2280S Precision DC Supply"),
    ("Keithley", "2281",    "PSU",  "SCPI_PSU", 1, "2281S Battery Simulator / DC Supply"),
    ("Keithley", "2290",    "PSU",  "SCPI_PSU", 1, "Series 2290 High Voltage Supply"),
    ("Keithley", "DMM6500", "DMM",  "SCPI_DMM_TTI", 1, "DMM6500 6.5-Digit Multimeter"),
    ("Keithley", "DMM7510", "DMM",  "SCPI_DMM_TTI", 1, "DMM7510 7.5-Digit Sampling Multimeter"),
    ("Keithley", "DMM7512", "DMM",  "SCPI_DMM_TTI", 2, "DMM7512 Dual 7.5-Digit Multimeter"),
    ("Keithley", "DAQ6510", "DMM",  "SCPI_DMM_TTI", 1, "DAQ6510 Data Acquisition System"),
    ("Keithley", "2000",    "DMM",  "SCPI_DMM", 1, "2000 6.5-Digit Multimeter"),
    ("Keithley", "2001",    "DMM",  "SCPI_DMM", 1, "2001 7.5-Digit Multimeter"),
    ("Keithley", "2002",    "DMM",  "SCPI_DMM", 1, "2002 8.5-Digit Multimeter"),
    ("Keithley", "2010",    "DMM",  "SCPI_DMM", 1, "2010 7.5-Digit Multimeter"),
    ("Keithley", "2100",    "DMM",  "SCPI_DMM", 1, "2100 6.5-Digit USB Multimeter"),
    ("Keithley", "2110",    "DMM",  "SCPI_DMM", 1, "2110 5.5-Digit Multimeter"),
    ("Keithley", "2700",    "DMM",  "SCPI_DMM", 1, "2700 Multimeter / DAQ"),
    ("Keithley", "2701",    "DMM",  "SCPI_DMM", 1, "2701 Ethernet Multimeter / DAQ"),
    ("Keithley", "2750",    "DMM",  "SCPI_DMM", 1, "2750 Multimeter / Switch System"),
    ("Keithley", "2380",    "LOAD", "SCPI_LOAD", 1, "Series 2380 DC Electronic Load"),
    ("Keithley", "2400",    "SMU",  "SCPI_SMU_LEGACY", 1, "2400 SourceMeter"),
    ("Keithley", "2401",    "SMU",  "SCPI_SMU_LEGACY", 1, "2401 SourceMeter"),
    ("Keithley", "2410",    "SMU",  "SCPI_SMU_LEGACY", 1, "2410 High-Voltage SourceMeter"),
    ("Keithley", "2420",    "SMU",  "SCPI_SMU_LEGACY", 1, "2420 High-Current SourceMeter"),
    ("Keithley", "2425",    "SMU",  "SCPI_SMU_LEGACY", 1, "2425 100 W SourceMeter"),
    ("Keithley", "2430",    "SMU",  "SCPI_SMU_LEGACY", 1, "2430 Pulse SourceMeter"),
    ("Keithley", "2440",    "SMU",  "SCPI_SMU_LEGACY", 1, "2440 5 A SourceMeter"),
    ("Keithley", "2450",    "SMU",  "SCPI_SMU_TTI", 1, "2450 Graphical SourceMeter"),
    ("Keithley", "2460",    "SMU",  "SCPI_SMU_TTI", 1, "2460 High-Current SourceMeter"),
    ("Keithley", "2461",    "SMU",  "SCPI_SMU_TTI", 1, "2461 Pulse SourceMeter"),
    ("Keithley", "2470",    "SMU",  "SCPI_SMU_TTI", 1, "2470 High-Voltage SourceMeter"),
    ("Keithley", "2601",    "SMU",  "TSP_SMU", 1, "2601B System SourceMeter"),
    ("Keithley", "2602",    "SMU",  "TSP_SMU", 2, "2602B Dual System SourceMeter"),
    ("Keithley", "2604",    "SMU",  "TSP_SMU", 2, "2604B Dual SourceMeter"),
    ("Keithley", "2606",    "SMU",  "TSP_SMU", 4, "2606B High-Density SourceMeter"),
    ("Keithley", "2611",    "SMU",  "TSP_SMU", 1, "2611B System SourceMeter"),
    ("Keithley", "2612",    "SMU",  "TSP_SMU", 2, "2612B Dual System SourceMeter"),
    ("Keithley", "2614",    "SMU",  "TSP_SMU", 2, "2614B Dual SourceMeter"),
    ("Keithley", "2634",    "SMU",  "TSP_SMU", 2, "2634B Dual SourceMeter"),
    ("Keithley", "2635",    "SMU",  "TSP_SMU", 1, "2635B Low-Current SourceMeter"),
    ("Keithley", "2636",    "SMU",  "TSP_SMU", 2, "2636B Dual Low-Current SourceMeter"),
    ("Keithley", "2651",    "SMU",  "TSP_SMU", 1, "2651A High-Power SourceMeter"),
    ("Keithley", "2657",    "SMU",  "TSP_SMU", 1, "2657A High-Voltage SourceMeter"),

    # ========================= Keysight / Agilent / HP =========================
    ("Keysight", "E363",    "PSU",  "SCPI_PSU", 1, "E3632A/E3633A/E3634A DC Power Supply"),
    ("Keysight", "E3631",   "PSU",  "SCPI_PSU", 3, "E3631A / E36311A / E36312A / E36313A Triple Output Supply"),
    ("Keysight", "E364",    "PSU",  "SCPI_PSU", 1, "E3640A-E3645A DC Power Supply"),
    ("Keysight", "E3646",   "PSU",  "SCPI_PSU", 2, "E3646A Dual Output Supply"),
    ("Keysight", "E3647",   "PSU",  "SCPI_PSU", 2, "E3647A Dual Output Supply"),
    ("Keysight", "E3648",   "PSU",  "SCPI_PSU", 2, "E3648A Dual Output Supply"),
    ("Keysight", "E3649",   "PSU",  "SCPI_PSU", 2, "E3649A Dual Output Supply"),
    ("Keysight", "E361",    "PSU",  "SCPI_PSU", 1, "E36100 Series DC Power Supply"),
    ("Keysight", "E3615",   "PSU",  "SCPI_PSU", 1, "E36150 Series Autoranging Supply"),
    ("Keysight", "E36231",  "PSU",  "SCPI_PSU", 1, "E36231A Autoranging Supply"),
    ("Keysight", "E36232",  "PSU",  "SCPI_PSU", 1, "E36232A Autoranging Supply"),
    ("Keysight", "E36233",  "PSU",  "SCPI_PSU", 2, "E36233A Dual Autoranging Supply"),
    ("Keysight", "E36234",  "PSU",  "SCPI_PSU", 2, "E36234A Dual Autoranging Supply"),
    ("Keysight", "EDU3631", "PSU",  "SCPI_PSU", 3, "EDU36311A Triple Output Supply"),
    ("Keysight", "N57",     "PSU",  "SCPI_PSU", 1, "N5700 Series System Supply"),
    ("Keysight", "N87",     "PSU",  "SCPI_PSU", 1, "N8700 Series System Supply"),
    ("Keysight", "N67",     "PSU",  "SCPI_PSU_CHANLIST", 4, "N6700 Modular Power System"),
    ("Keysight", "344",     "DMM",  "SCPI_DMM", 1, "Truevolt / 344xx Digital Multimeter"),
    ("Keysight", "EDU344",  "DMM",  "SCPI_DMM", 1, "EDU34450A Digital Multimeter"),
    ("Keysight", "EL341",   "LOAD", "SCPI_LOAD_SOUR", 1, "EL34143A DC Electronic Load"),
    ("Keysight", "EL342",   "LOAD", "SCPI_LOAD_SOUR", 1, "EL34243A DC Electronic Load"),
    ("Keysight", "N330",    "LOAD", "SCPI_LOAD", 1, "N3300 Series DC Electronic Load"),
    ("Keysight", "B2901",   "SMU",  "KEYSIGHT_SMU", 1, "B2901A/B Precision SMU"),
    ("Keysight", "B2902",   "SMU",  "KEYSIGHT_SMU", 2, "B2902A/B Precision SMU"),
    ("Keysight", "B2911",   "SMU",  "KEYSIGHT_SMU", 1, "B2911A/B Precision SMU"),
    ("Keysight", "B2912",   "SMU",  "KEYSIGHT_SMU", 2, "B2912A/B Precision SMU"),
    ("Keysight", "B2961",   "SMU",  "KEYSIGHT_SMU", 1, "B2961A/B Low-Noise Power Source"),
    ("Keysight", "B2962",   "SMU",  "KEYSIGHT_SMU", 2, "B2962A/B Low-Noise Power Source"),

    # ========================= Tektronix =========================
    ("Tektronix", "PWS2",   "PSU",  "SCPI_PSU", 1, "PWS2000 Series DC Power Supply"),
    ("Tektronix", "PWS4",   "PSU",  "SCPI_PSU", 1, "PWS4000 Series DC Power Supply"),
    ("Tektronix", "DMM4040", "DMM", "SCPI_DMM", 1, "DMM4040 6.5-Digit Multimeter"),
    ("Tektronix", "DMM4050", "DMM", "SCPI_DMM", 1, "DMM4050 6.5-Digit Multimeter"),
    ("Tektronix", "DMM4020", "DMM", "FLUKE_DMM_LEGACY", 1, "DMM4020 5.5-Digit Multimeter"),

    # ========================= Rohde & Schwarz / Hameg =========================
    ("Rohde & Schwarz", "HMC8041", "PSU", "SCPI_PSU", 1, "HMC8041 Power Supply"),
    ("Rohde & Schwarz", "HMC8042", "PSU", "SCPI_PSU", 2, "HMC8042 Power Supply"),
    ("Rohde & Schwarz", "HMC8043", "PSU", "SCPI_PSU", 3, "HMC8043 Power Supply"),
    ("Rohde & Schwarz", "HMP2020", "PSU", "SCPI_PSU", 2, "HMP2020 Power Supply"),
    ("Rohde & Schwarz", "HMP2030", "PSU", "SCPI_PSU", 3, "HMP2030 Power Supply"),
    ("Rohde & Schwarz", "HMP4030", "PSU", "SCPI_PSU", 3, "HMP4030 Power Supply"),
    ("Rohde & Schwarz", "HMP4040", "PSU", "SCPI_PSU", 4, "HMP4040 Power Supply"),
    ("Rohde & Schwarz", "NGE102",  "PSU", "SCPI_PSU", 2, "NGE102B Power Supply"),
    ("Rohde & Schwarz", "NGE103",  "PSU", "SCPI_PSU", 3, "NGE103B Power Supply"),
    ("Rohde & Schwarz", "NGA101",  "PSU", "SCPI_PSU", 1, "NGA101 Power Supply"),
    ("Rohde & Schwarz", "NGA102",  "PSU", "SCPI_PSU", 2, "NGA102 Power Supply"),
    ("Rohde & Schwarz", "NGA141",  "PSU", "SCPI_PSU", 1, "NGA141 Power Supply"),
    ("Rohde & Schwarz", "NGA142",  "PSU", "SCPI_PSU", 2, "NGA142 Power Supply"),
    ("Rohde & Schwarz", "NGL201",  "PSU", "SCPI_PSU", 1, "NGL201 Power Supply"),
    ("Rohde & Schwarz", "NGL202",  "PSU", "SCPI_PSU", 2, "NGL202 Power Supply"),
    ("Rohde & Schwarz", "NGM201",  "PSU", "SCPI_PSU", 1, "NGM201 Power Supply"),
    ("Rohde & Schwarz", "NGM202",  "PSU", "SCPI_PSU", 2, "NGM202 Power Supply"),
    ("Rohde & Schwarz", "NGP802",  "PSU", "SCPI_PSU", 2, "NGP802 Power Supply"),
    ("Rohde & Schwarz", "NGP822",  "PSU", "SCPI_PSU", 2, "NGP822 Power Supply"),
    ("Rohde & Schwarz", "NGP804",  "PSU", "SCPI_PSU", 4, "NGP804 Power Supply"),
    ("Rohde & Schwarz", "NGP814",  "PSU", "SCPI_PSU", 4, "NGP814 Power Supply"),
    ("Rohde & Schwarz", "NGP824",  "PSU", "SCPI_PSU", 4, "NGP824 Power Supply"),
    ("Rohde & Schwarz", "NGU",     "PSU", "SCPI_PSU", 1, "NGU201/NGU401 Source Measure Supply"),
    ("Rohde & Schwarz", "HMC8012", "DMM", "SCPI_DMM", 1, "HMC8012 Digital Multimeter"),

    # ========================= Fluke =========================
    ("Fluke", "8845",       "DMM",  "SCPI_DMM", 1, "8845A 6.5-Digit Multimeter"),
    ("Fluke", "8846",       "DMM",  "SCPI_DMM", 1, "8846A 6.5-Digit Multimeter"),
    ("Fluke", "8558",       "DMM",  "SCPI_DMM", 1, "8558A 8.5-Digit Multimeter"),
    ("Fluke", "8588",       "DMM",  "SCPI_DMM", 1, "8588A 8.5-Digit Reference Multimeter"),
    ("Fluke", "8808",       "DMM",  "FLUKE_DMM_LEGACY", 1, "8808A 5.5-Digit Multimeter"),
    ("Fluke", "45",         "DMM",  "FLUKE_DMM_LEGACY", 1, "Fluke 45 Dual Display Multimeter"),

    # ========================= Rigol =========================
    ("Rigol", "DP71",       "PSU",  "SCPI_PSU_INSTCH", 1, "DP700 Series Power Supply"),
    ("Rigol", "DP811",      "PSU",  "SCPI_PSU_INSTCH", 1, "DP811 Power Supply"),
    ("Rigol", "DP813",      "PSU",  "SCPI_PSU_INSTCH", 1, "DP813 Power Supply"),
    ("Rigol", "DP821",      "PSU",  "SCPI_PSU_INSTCH", 2, "DP821 Power Supply"),
    ("Rigol", "DP831",      "PSU",  "SCPI_PSU_INSTCH", 3, "DP831 Power Supply"),
    ("Rigol", "DP832",      "PSU",  "SCPI_PSU_INSTCH", 3, "DP832 / DP832A Power Supply"),
    ("Rigol", "DP9",        "PSU",  "SCPI_PSU_INSTCH", 3, "DP900 Series Power Supply"),
    ("Rigol", "DP2031",     "PSU",  "SCPI_PSU_INSTCH", 3, "DP2031 Power Supply"),
    ("Rigol", "DM3058",     "DMM",  "RIGOL_DMM", 1, "DM3058 5.5-Digit Multimeter"),
    ("Rigol", "DM3068",     "DMM",  "RIGOL_DMM", 1, "DM3068 6.5-Digit Multimeter"),
    ("Rigol", "DM858",      "DMM",  "SCPI_DMM", 1, "DM858 5.5-Digit Multimeter"),
    ("Rigol", "DL30",       "LOAD", "SCPI_LOAD_SOUR", 1, "DL3000 Series DC Electronic Load"),

    # ========================= OWON =========================
    ("OWON", "SPE",         "PSU",  "SCPI_PSU", 1, "SPE Series Power Supply"),
    ("OWON", "SPM",         "PSU",  "SCPI_PSU", 1, "SPM Series Power Supply"),
    ("OWON", "SP",          "PSU",  "SCPI_PSU", 1, "SP Series Power Supply"),
    ("OWON", "P4",          "PSU",  "SCPI_PSU", 1, "P4000 Series Power Supply"),
    ("OWON", "ODP",         "PSU",  "SCPI_PSU_INSTCH", 3, "ODP Series Multi-Channel Power Supply"),
    ("OWON", "XDM",         "DMM",  "OWON_DMM", 1, "XDM Series Bench Multimeter"),
    ("OWON", "OEL",         "LOAD", "SCPI_LOAD", 1, "OEL Series DC Electronic Load"),

    # ========================= Siglent =========================
    ("Siglent", "SPD1",     "PSU",  "SIGLENT_PSU", 1, "SPD1000X Series Power Supply"),
    ("Siglent", "SPD3303",  "PSU",  "SIGLENT_PSU", 2, "SPD3303X / X-E Power Supply"),
    ("Siglent", "SPD4",     "PSU",  "SIGLENT_PSU", 4, "SPD4000X Series Power Supply"),
    ("Siglent", "SDM",      "DMM",  "SCPI_DMM", 1, "SDM3000 Series Multimeter"),
    ("Siglent", "SDL",      "LOAD", "SCPI_LOAD_SOUR", 1, "SDL1000X Series DC Electronic Load"),

    # ========================= GW Instek =========================
    ("GW Instek", "GPD-2303", "PSU", "GPD_PSU", 2, "GPD-2303S Power Supply"),
    ("GW Instek", "GPD-3303", "PSU", "GPD_PSU", 2, "GPD-3303S/D Power Supply"),
    ("GW Instek", "GPD-4303", "PSU", "GPD_PSU", 4, "GPD-4303S Power Supply"),
    ("GW Instek", "PSW",      "PSU", "SCPI_PSU", 1, "PSW Series Power Supply"),
    ("GW Instek", "PSB",      "PSU", "SCPI_PSU", 1, "PSB-2000 Series Power Supply"),
    ("GW Instek", "PFR",      "PSU", "SCPI_PSU", 1, "PFR-100 Series Power Supply"),
    ("GW Instek", "GDM-8",    "DMM", "SCPI_DMM", 1, "GDM-8000 Series Multimeter"),

    # ========================= B&K Precision =========================
    ("B&K Precision", "9129", "PSU", "SCPI_PSU", 3, "9129B Triple Output Supply"),
    ("B&K Precision", "9130", "PSU", "SCPI_PSU", 3, "9130B Triple Output Supply"),
    ("B&K Precision", "9131", "PSU", "SCPI_PSU", 3, "9131B Triple Output Supply"),
    ("B&K Precision", "911",  "PSU", "SCPI_PSU", 1, "9110 Series Power Supply"),
    ("B&K Precision", "920",  "PSU", "SCPI_PSU", 1, "9200 Series Power Supply"),
    ("B&K Precision", "549",  "DMM", "SCPI_DMM", 1, "5490 Series Multimeter"),
    ("B&K Precision", "86",   "LOAD", "SCPI_LOAD", 1, "8600 Series DC Electronic Load"),

    # ========================= ITECH =========================
    ("ITECH", "IT6",        "PSU",  "SCPI_PSU", 1, "IT6000 Series Power Supply"),
    ("ITECH", "IT63",       "PSU",  "SCPI_PSU", 3, "IT6300 Series Triple Output Supply"),
    ("ITECH", "IT8",        "LOAD", "SCPI_LOAD", 1, "IT8000 Series DC Electronic Load"),

    # ========================= UNI-T =========================
    ("UNI-T", "UDP3305",    "PSU",  "SCPI_PSU_INSTCH", 3, "UDP3305S Power Supply"),
    ("UNI-T", "UDP6",       "PSU",  "SCPI_PSU", 1, "UDP6700 Series Power Supply"),
    ("UNI-T", "UT880",      "DMM",  "SCPI_DMM", 1, "UT8800 Series Bench Multimeter"),
    ("UNI-T", "UDM",        "DMM",  "SCPI_DMM", 1, "UDM Series Bench Multimeter"),
    ("UNI-T", "UTL8",       "LOAD", "SCPI_LOAD", 1, "UTL8000 Series DC Electronic Load"),

    # ========================= Aim-TTi =========================
    ("Aim-TTi", "CPX400S",  "PSU",  "TTI_PSU", 1, "CPX400SP Power Supply"),
    ("Aim-TTi", "CPX400D",  "PSU",  "TTI_PSU", 2, "CPX400DP Dual Power Supply"),
    ("Aim-TTi", "CPX200D",  "PSU",  "TTI_PSU", 2, "CPX200DP Dual Power Supply"),
    ("Aim-TTi", "QL",       "PSU",  "TTI_PSU", 1, "QL-P Series Power Supply"),
    ("Aim-TTi", "QL355TP",  "PSU",  "TTI_PSU", 2, "QL355TP Dual Power Supply"),
    ("Aim-TTi", "QL564TP",  "PSU",  "TTI_PSU", 2, "QL564TP Dual Power Supply"),
    ("Aim-TTi", "MX100TP",  "PSU",  "TTI_PSU", 3, "MX100TP Triple Power Supply"),
    ("Aim-TTi", "MX180TP",  "PSU",  "TTI_PSU", 3, "MX180TP Triple Power Supply"),
    ("Aim-TTi", "MX100QP",  "PSU",  "TTI_PSU", 4, "MX100QP Quad Power Supply"),
    ("Aim-TTi", "MX103QP",  "PSU",  "TTI_PSU", 4, "MX103QP Quad Power Supply"),
    ("Aim-TTi", "PL",       "PSU",  "TTI_PSU", 1, "PL-P Series Power Supply"),
    ("Aim-TTi", "PL303QMD", "PSU",  "TTI_PSU", 2, "PL303QMD-P Dual Power Supply"),
    ("Aim-TTi", "PL303QMT", "PSU",  "TTI_PSU", 3, "PL303QMT-P Triple Power Supply"),
    ("Aim-TTi", "EX",       "PSU",  "TTI_PSU", 1, "EX-R Series Power Supply"),
]

# Instruments that must be put in remote mode (SYST:REM) before they accept settings
REMOTE_REQUIRED_VENDORS = {"ITECH", "B&K Precision"}


def _entry(vendor, prefix, category, dialect, channels, name):
    return {"vendor": vendor, "family": prefix.upper(), "category": category,
            "dialect": dialect, "channels": channels, "name": name}


SUPPORTED_MODELS = [_entry(*m) for m in _MODELS]


def register_model(vendor, prefix, category, dialect, channels=1, name="", vendor_aliases=None):
    """
    Add (or override) a model at run time, e.g.
        inst.register_model("Rigol", "DP932", "PSU", "SCPI_PSU_INSTCH", 3)
    `vendor_aliases` adds new manufacturer strings for an unknown vendor.
    """
    if vendor_aliases:
        VENDORS.setdefault(vendor, []).extend(a.upper() for a in vendor_aliases)
    elif vendor not in VENDORS:
        VENDORS[vendor] = [vendor.upper()]
    SUPPORTED_MODELS.insert(0, _entry(vendor, prefix, category.upper(), dialect, channels,
                                      name or f"{vendor} {prefix}"))


# VISA timeout used while probing resources with *IDN? (ms). Kept short so an
# unused serial port or a powered-off instrument does not stall the scan.
SCAN_TIMEOUT_MS = 2000

rm = None                 # shared pyvisa ResourceManager
_instrument_info = {}     # id(resource) -> info dict returned by identify()


def init(backend=None):
    """Create the shared VISA resource manager. Optional `backend`, e.g. "@py" for pyvisa-py."""
    global rm
    if rm is None:
        rm = pyvisa.ResourceManager(backend) if backend else pyvisa.ResourceManager()
    return rm


def _get_rm():
    return rm if rm is not None else init()


def _find_vendor(manufacturer):
    m = manufacturer.upper().strip()
    if m in ("HP", "HEWLETT PACKARD"):
        return "Keysight"
    for vendor, aliases in VENDORS.items():
        if any(a in m for a in aliases):
            return vendor
    return None


def identify(idn):
    """
    Parse an *IDN? string and look the model up in SUPPORTED_MODELS.
    Returns a dict (vendor, model, serial, firmware, category, dialect, channels, name, ...)
    or None if the instrument is not supported.
    """
    idn = idn.strip()
    fields = [f.strip() for f in idn.split(",")]
    if len(fields) >= 2:
        manufacturer, model = fields[0], fields[1]
    else:
        parts = idn.split()
        if len(parts) < 2:
            return None
        manufacturer, model = parts[0], parts[1]

    vendor = _find_vendor(manufacturer)
    if vendor is None:
        return None

    # "MODEL 2450" -> "2450",  "DP832A" stays,  "GPD-4303S" stays
    model = re.sub(r"^MODEL\s*", "", model.upper()).strip()

    # Keithley instruments sometimes report Tektronix and vice versa
    vendors = {"Keithley", "Tektronix"} if vendor in ("Keithley", "Tektronix") else {vendor}

    best = None
    for entry in SUPPORTED_MODELS:
        if entry["vendor"] in vendors and model.startswith(entry["family"]):
            if best is None or len(entry["family"]) > len(best["family"]):
                best = entry
    if best is None:
        return None

    info = dict(best)
    info.update({
        "manufacturer": manufacturer,
        "model": model,
        "serial": fields[2] if len(fields) > 2 else "",
        "firmware": fields[3] if len(fields) > 3 else "",
        "idn": idn,
    })
    return info


def get_info(inst):
    """Return the identification dict of an instrument opened by this library (or None)."""
    if inst is None:
        return None
    return _instrument_info.get(id(inst))


def _open_and_identify(resource):
    """Open one VISA resource, ask *IDN? and return (inst, idn) or (None, None)."""
    inst = None
    try:
        inst = _get_rm().open_resource(resource)
        old_timeout = inst.timeout
        inst.timeout = SCAN_TIMEOUT_MS
        inst.write_termination = '\n'
        inst.read_termination = '\n'
        idn = inst.query("*IDN?").strip()
        inst.timeout = old_timeout
        return inst, idn
    except Exception:
        if inst is not None:
            try:
                inst.close()
            except Exception:
                pass
        return None, None


def _register(inst, info, resource):
    info["resource"] = resource
    _instrument_info[id(inst)] = info
    if info.get("vendor") in REMOTE_REQUIRED_VENDORS:
        try:
            inst.write("SYST:REM")
        except Exception:
            pass


def scan(verbose=True):
    """
    Probe every VISA resource and return a list of supported instruments:
    [{"resource": "USB0::...", "vendor": "Rigol", "category": "PSU", "model": "DP832A", ...}, ...]
    The instruments are closed again after scanning.
    """
    found = []
    for resource in _get_rm().list_resources():
        inst, idn = _open_and_identify(resource)
        if inst is None:
            continue
        info = identify(idn)
        inst.close()
        if info is None:
            if verbose:
                print(f"  [----]  {resource:<45} not supported: {idn}")
            continue
        info["resource"] = resource
        found.append(info)
        if verbose:
            print(f"  [{info['category']:<4}]  {resource:<45} {info['vendor']} {info['model']}  ({info['name']})")
    if verbose and not found:
        print("No supported instruments found.")
    return found


def list_supported_models(category=None, vendor=None):
    """Print the table of supported models, optionally filtered by category and/or vendor."""
    for e in SUPPORTED_MODELS:
        if category and e["category"] != category.upper():
            continue
        if vendor and vendor.upper() not in e["vendor"].upper():
            continue
        print(f"{e['category']:<5} {e['vendor']:<16} {e['family']:<10} {e['name']}")


def find_instrument(idn_filters, resource=None):
    """
    Connect to the first instrument whose *IDN? contains every string in idn_filters.
    If `resource` is given (e.g. "TCPIP0::192.168.0.10::inst0::INSTR") only that one is tried.
    """
    resources = [resource] if resource else _get_rm().list_resources()
    for res in resources:
        inst, idn = _open_and_identify(res)
        if inst is None:
            continue
        if all(f.upper() in idn.upper() for f in idn_filters):
            _register(inst, identify(idn) or {"idn": idn}, res)
            print(f"Connected to {idn}")
            return inst
        inst.close()
    print(f"No instrument found matching filters {idn_filters}")
    return None


def find_by_category(category, model=None, resource=None, index=0, vendor=None):
    """
    Auto-detect and connect to a supported instrument of the given category
    ("PSU", "DMM", "LOAD" or "SMU").

    model    : optional model filter, e.g. "DP832" or "34461"
    vendor   : optional vendor filter, e.g. "Rigol" or "Keysight"
    resource : optional VISA address to use instead of scanning
    index    : pick the n-th match when several instruments of the same kind are connected
    """
    category = category.upper()
    resources = [resource] if resource else _get_rm().list_resources()
    matches = 0
    for res in resources:
        inst, idn = _open_and_identify(res)
        if inst is None:
            continue
        info = identify(idn)
        ok = (info is not None and info["category"] == category
              and (model is None or model.upper() in info["model"])
              and (vendor is None or vendor.upper() in info["vendor"].upper()))
        if ok and matches == index:
            _register(inst, info, res)
            print(f"Connected to {category}: {info['vendor']} {info['model']} ({info['name']}) at {res}")
            return inst
        if ok:
            matches += 1
        inst.close()

    what = " ".join(x for x in (vendor, category, f"model {model}" if model else None) if x)
    print(f"No {what} found.")
    return None


def find_power_supply(model=None, resource=None, index=0, vendor=None):
    return find_by_category("PSU", model, resource, index, vendor)


def find_DMM(model=None, resource=None, index=0, vendor=None):
    return find_by_category("DMM", model, resource, index, vendor)


def find_DMM6500():
    return find_by_category("DMM", "DMM6500")


def find_dc_LOAD(model=None, resource=None, index=0, vendor=None):
    return find_by_category("LOAD", model, resource, index, vendor)


def find_SMU(model=None, resource=None, index=0, vendor=None):
    return find_by_category("SMU", model, resource, index, vendor)


def connect_all(verbose=True):
    """
    Scan once and connect to every supported instrument.
    Returns {"PSU": [...], "DMM": [...], "LOAD": [...], "SMU": [...]}.
    """
    result = {"PSU": [], "DMM": [], "LOAD": [], "SMU": []}
    for info in scan(verbose=verbose):
        inst = find_by_category(info["category"], resource=info["resource"])
        if inst is not None:
            result[info["category"]].append(inst)
    return result


def _turn_off(inst):
    """Disable the output/input of an instrument according to its category."""
    info = get_info(inst) or {}
    category = info.get("category")

    if category == "PSU":
        import PSU_LIB
        PSU_LIB.output_PSU(inst, False)            # every channel
    elif category == "LOAD":
        import LOAD_LIB
        LOAD_LIB.output_LOAD(inst, False)
    elif category == "SMU":
        import SMU_LIB
        for ch in range(1, info.get("channels", 1) + 1):
            SMU_LIB.output_SMU(inst, False, ch)
    elif category == "DMM":
        pass  # nothing to turn off
    else:
        # Unknown instrument: try the usual commands
        idn = inst.query("*IDN?").upper()
        if "DMM" not in idn:
            inst.write("OUTP OFF")
            inst.write("INPUT OFF")


# Close instruments safely
def close_all(instruments):
    """Turn off outputs/inputs where it applies and close every instrument in the list."""
    global rm
    for inst in instruments:
        try:
            if inst is not None:
                try:
                    _turn_off(inst)
                except Exception:
                    pass  # not all instruments accept the off command
                _instrument_info.pop(id(inst), None)
                inst.close()
        except Exception as e:
            print(f"Error closing instrument: {e}")
    if rm is not None:
        rm.close()
        rm = None
