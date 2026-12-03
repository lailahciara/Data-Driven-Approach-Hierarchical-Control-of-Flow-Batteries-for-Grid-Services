"""Grid model creation for pandapower networks."""

def create_grid():
    import pandapower.networks as pn
    return pn.case118()
