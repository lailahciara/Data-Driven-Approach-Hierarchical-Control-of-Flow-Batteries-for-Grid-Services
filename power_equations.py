"""Power flow equations for AC power system."""
import numpy as np

def nodal_power(ybus, voltage, base_mva=100):
    # S = V * conjugate(Ybus @ V); per-unit to MW + j MVAr
    return voltage * np.conj(ybus @ voltage) * base_mva
