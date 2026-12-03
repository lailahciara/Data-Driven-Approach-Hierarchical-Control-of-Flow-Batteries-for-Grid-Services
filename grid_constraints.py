"""Grid constraint checking for pandapower networks."""

def check_grid_constraints(net):
    v = net.res_bus.vm_pu
    gen = net.res_gen.p_mw
    ext = net.res_ext_grid.p_mw
    tol = 1e-5
    return {
        'voltage_violations': int(((v < net.bus.min_vm_pu-tol) | (v > net.bus.max_vm_pu+tol)).sum()),
        'generator_p_violations': int(((gen < net.gen.min_p_mw-tol) | (gen > net.gen.max_p_mw+tol)).sum()),
        'slack_p_violations': int(((ext < net.ext_grid.min_p_mw-tol) | (ext > net.ext_grid.max_p_mw+tol)).sum()),
        'line_overloads_as_provided': int((net.res_line.loading_percent>100).sum()),
        'transformer_overloads_as_provided': int((net.res_trafo.loading_percent>100).sum()),
    }
