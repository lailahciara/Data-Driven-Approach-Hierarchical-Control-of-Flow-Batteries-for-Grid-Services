"""Y-bus matrix extraction from pandapower internal data structures."""
def extract_ybus(net):
    # Internal ordering; do not assume external bus labels match.
    return net['_ppc']['internal']['Ybus']
