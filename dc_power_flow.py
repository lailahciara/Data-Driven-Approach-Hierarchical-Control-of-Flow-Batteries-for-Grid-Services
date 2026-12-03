"""DC power flow solver using pandapower."""
from copy import deepcopy

def solve_dc(net): 
    import pandapower as pp
    dc = deepcopy(net)
    pp.rundcpp(dc)
    return dc
