"""Unit tests for flow battery and MILP dispatch scheduling.
Caps the battery SOC at the supervisory bounds
"""

import unittest
import numpy as np
from battery.flow_battery import ReducedFlowBattery, BatteryParameters, shunt_current
from optimization.milp_dispatch import schedule
from data_collection.synthetic_training import make_training_data

class TestPhysics(unittest.TestCase):
    def test_idle(self):
        b=ReducedFlowBattery(); r=b.step(0,1)
        self.assertEqual(r['actual_ac_mw'],0); self.assertEqual(b.soc,.5)
    def test_charge_discharge(self):
        b=ReducedFlowBattery(); p=b.p
        c=b.step(-4,1); self.assertAlmostEqual(c['actual_ac_mw'],-4,places=6)
        self.assertGreater(c['soc_end'],.5)
        self.assertAlmostEqual(c['soc_end']-c['soc_start'],p.cells*c['module_current_a']*3600/(96485.33212*p.volume_l*p.concentration_m),places=9)
        d=b.step(4,1); self.assertAlmostEqual(d['actual_ac_mw'],4,places=6)
        self.assertLess(d['soc_end'],d['soc_start'])
        self.assertGreater(d['pump_mwh'],0)
        self.assertLess(d['actual_ac_mw'],d['dc_export_mw'])
    def test_curtailment(self):
        b=ReducedFlowBattery(); r=b.step(1000,4)
        self.assertGreater(r['curtailed_mwh'],0)
        self.assertGreaterEqual(b.soc,b.p.soc_min-1e-9)
        self.assertLessEqual(abs(r['module_current_a']),b.p.max_current_a)
        r=b.step(-1000,4)
        self.assertLessEqual(b.soc,b.p.soc_max+1e-9)
        self.assertGreater(r['curtailed_mwh'],0)
    def test_shunt_helper(self):
        self.assertAlmostEqual(shunt_current(2,4),.5)
    def test_refinement(self):
        from dataclasses import replace
        a=ReducedFlowBattery(); b=ReducedFlowBattery(replace(a.p,max_step_hours=1/24))
        a.step(4,1); b.step(4,1)
        self.assertLess(abs(a.soc-b.soc),.001)

class TestSchedule(unittest.TestCase):
    def test_terminal_energy(self):
        p=BatteryParameters(); cap=p.nominal_mwh
        z=schedule(np.full(24,4242.),np.r_[np.full(12,20.),np.full(12,70.)],cap*.5,cap)
        self.assertAlmostEqual(z['scheduled_energy_mwh'][-1],cap*.5,places=6)
        self.assertTrue(np.all(abs(z['requested_ac_mw'])<=10+1e-6))
        self.assertTrue(np.all(z['scheduled_energy_mwh']>=.1*cap-1e-6))
        self.assertTrue(np.all(z['scheduled_energy_mwh']<=.9*cap+1e-6))
        self.assertLess(z['requested_ac_mw'][:12].sum(),0)
        self.assertGreater(z['requested_ac_mw'][12:].sum(),0)
    def test_synthetic_cutoff(self):
        df,c=make_training_data(20,7)
        self.assertEqual((df.timestamp<c).sum(),480)
        self.assertEqual((df.timestamp>=c).sum(),168)

if __name__=='__main__': unittest.main()
