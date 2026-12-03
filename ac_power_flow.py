"""AC power flow solver using pandapower."""
def solve_ac(net):
    import pandapower as pp
    pp.runpp(net, algorithm='nr', calculate_voltage_angles=True,
             enforce_q_lims=True, max_iteration=50, tolerance_mva=1e-8, numba=False)
    if not net.converged:
        raise RuntimeError('AC power flow failed')
    return net
