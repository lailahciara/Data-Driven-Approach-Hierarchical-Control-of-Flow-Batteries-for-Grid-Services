"""Reduced ideal-series, balanced single-redox-couple flow battery.
Source: ASCEND slides 5–10; power grid equations draft, eqs. 4.2,
5.1–5.8, 7.2–7.6, 8.7, 10.7, 11.1–11.6. 
NOT Yale's full plant, but a simplified model and uses provided parameters and equations.
All parameters below are illustrative assumptions, not measured or calibrated.
"""
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq, minimize_scalar
F = 96485.33212 #C/mol, not a fitted parameter; used in eqs. 7.3–7.4, 8.7, 11.1–11.6
R = 8.314462618 #J/(mol K), not a fitted parameter; used in eqs. 5.1, 5.6, 11.1–11.6

@dataclass(frozen=True)
class BatteryParameters: # Illustrative assumptions, not measured or calibrated
    modules: int = 1000       # identical independent modules in parallel
    cells: int = 100         # series cells per module
    tank_l: float = 900.0    # per electrolyte side, per module
    holdup_l: float = 1.0    # per cell and side
    concentration_m: float = 1.0
    temperature_k: float = 298.15
    formal_positive_v: float = 0.8
    formal_negative_v: float = -0.4
    kinetic_a_per_m: float = 200.0  # K in eq. 5.2, assumed symmetric
    film_m_per_a: float = 0.0008    # f in eq. 5.4, assumed fixed flow
    cell_resistance_ohm: float = 0.0005
    bus_resistance_ohm: float = 0.01
    max_current_a: float = 100.0
    min_cell_voltage_v: float = 0.7
    max_cell_voltage_v: float = 1.65
    flow_m3_s: float = 0.001  # each electrolyte side, per module
    pressure_pa: float = 20000.0
    pump_efficiency: float = 0.7
    inverter_efficiency: float = 0.97
    soc_min: float = 0.1      # added supervisory bounds, not Yale implementation
    soc_max: float = 0.9
    initial_soc: float = 0.5
    max_step_hours: float = 1/12

    @property
    def volume_l(self):  # slide 9 / Eq. 8.1
        return self.tank_l + self.cells*self.holdup_l #returns total electrolyte volume per module, including cell holdup

    @property
    def nominal_mwh(self):  # scheduling proxy, not exact thermodynamic energy
        return (self.modules*F*self.volume_l*self.concentration_m*
                (self.formal_positive_v-self.formal_negative_v)/3.6e9)

    @property
    def pump_mw(self):  # slide 10, Eq. 10.7; both sides, AC auxiliaries assumption
        return 2*self.modules*self.pressure_pa*self.flow_m3_s/self.pump_efficiency/1e6


def shunt_current(delta_phi_v, path_resistance_ohm):
   # slide 10. Diagnostic helper only; no connected shunt network is solved
    if path_resistance_ohm <= 0:
        raise ValueError('Positive path resistance required')
    return delta_phi_v/path_resistance_ohm

class ReducedFlowBattery:
    def __init__(self, p=BatteryParameters()):
        self.p = p
        self.soc = p.initial_soc

    def concentrations(self):
        # Eq. 8.7, balanced single couple. Uniform shared inventory (ideal stack).
        c, s = self.p.concentration_m, self.soc
        return c*s, c*(1-s), c*(1-s), c*s # pos Ox, pos Red, neg Ox, neg Red

    def electrode(self, i, ox, red, e0):
        # Eq. 5.6: surface concentrations; symmetric (alpha=0.5) BV inversion.
        p=self.p; rt=R*p.temperature_k/F
        sox, sred=ox+p.film_m_per_a*i, red-p.film_m_per_a*i
        if min(sox,sred,ox,red)<=0:
            raise ValueError('Film or inventory limit')
        bulk=e0+rt*np.log(ox/red)  # Eq. 5.1
        surface=e0+rt*np.log(sox/sred)
        ct=2*rt*np.arcsinh(i/(2*p.kinetic_a_per_m*np.sqrt(sox*sred)))
        return bulk, ct, surface-bulk

    def voltage(self, i):
        p=self.p; po,pr,no,nr=self.concentrations()
        ep,cp,mp=self.electrode(i,po,pr,p.formal_positive_v)
        en,cn,mn=self.electrode(-i,no,nr,p.formal_negative_v)
        ocv,ct,mt=ep-en,cp-cn,mp-mn
        ohmic=i*p.cell_resistance_ohm
        cell=ocv+ct+mt+ohmic # slides 5–6
        stack=p.cells*cell+i*p.bus_resistance_ohm # Eq. 7.2
        return stack,cell,ocv,ct,mt,ohmic

    def ac_power(self, i):
        # Native positive current = charging. Grid positive MW = export.
        dc_export=-i*self.voltage(i)[0]*self.p.modules/1e6
        eta=self.p.inverter_efficiency
        converted=dc_export*eta if dc_export>=0 else dc_export/eta
        return converted-self.p.pump_mw if i!=0 else 0.0

    def _current_limit(self, direction, dt):
        p=self.p; po,pr,no,nr=self.concentrations()
        # Eq. 5.10 film bounds. Eq. 7.3–7.4 shared-inventory Faraday balance.
        film=min(pr,no) if direction>0 else min(po,nr)
        ds=p.soc_max-self.soc if direction>0 else self.soc-p.soc_min
        inventory=max(0,ds)*F*p.volume_l*p.concentration_m/(p.cells*dt*3600)
        cap=min(p.max_current_a, film/p.film_m_per_a*(1-1e-8), inventory)
        if cap<=1e-10: return 0.0
        bound=p.max_cell_voltage_v if direction>0 else p.min_cell_voltage_v
        def margin(m):
            v=self.voltage(direction*m)[1]
            return direction*(bound-v)
        if margin(0)<0: return 0.0
        if margin(cap)<0: cap=brentq(margin,0,cap)
        # Follow the normal high-voltage discharge branch; find maximum DC power.
        if direction<0 and cap>1e-9:
            f=lambda m: -m*self.voltage(-m)[0]
            opt=minimize_scalar(f,bounds=(0,cap),method='bounded')
            if opt.success and f(opt.x)<f(cap)-1e-7: cap=opt.x
        return cap

    def _point(self, request, dt):
        p=self.p
        if abs(request)<1e-12: return 0.0
        direction=-1 if request>0 else 1
        cap=self._current_limit(direction,dt)
        if cap<=1e-10: return 0.0
        # With fixed active pumps, very small charging requests may be unachievable.
        if direction>0 and abs(request)<=p.pump_mw: return 0.0
        if direction<0 and self.ac_power(-cap)<=0: return 0.0
        # Continuous active-pump AC mapping at i=0 for the root solver.
        def active(m):
            i=direction*m
            dc=-i*self.voltage(i)[0]*p.modules/1e6
            return (dc*p.inverter_efficiency if dc>=0 else dc/p.inverter_efficiency)-p.pump_mw
        target=float(np.clip(request,min(active(0),active(cap)),max(active(0),active(cap))))
        m=brentq(lambda m: active(m)-target,0,cap)
        return direction*m if m>1e-10 else 0.0

    def step(self, requested_ac_mw, dt_hours=1.0): #Default 1 hr
        if not np.isfinite(requested_ac_mw) or not np.isfinite(dt_hours) or dt_hours<=0: # extra validity
            raise ValueError('Invalid request or duration')
        p=self.p; n=int(np.ceil(dt_hours/p.max_step_hours)); dt=dt_hours/n
        acc=np.zeros(9); start=self.soc; curtailed=0.0
        for _ in range(n):
            i=self._point(requested_ac_mw,dt)
            stack,cell,ocv,ct,mt,ohmic=self.voltage(i)
            delivered=self.ac_power(i)
            # Eq. 7.3–7.4: N cells react with one common inventory; native I>0 charge.
            self.soc += p.cells*i*dt*3600/(F*p.volume_l*p.concentration_m)
            if not p.soc_min-1e-9 <= self.soc <= p.soc_max+1e-9:
                raise RuntimeError('SOC violation')
            self.soc=float(np.clip(self.soc,p.soc_min,p.soc_max))
            pump=p.pump_mw if i!=0 else 0.
            dc=-i*stack*p.modules/1e6
            acc+=np.array([delivered,dc,i,stack,ocv,ct,mt,ohmic,pump])/n
            curtailed+=max(abs(requested_ac_mw)-abs(delivered),0)*dt
        # parameters for reporting
        keys=['actual_ac_mw','dc_export_mw','module_current_a','stack_voltage_v',
              'cell_ocv_v','cell_activation_v','cell_mass_transport_v','cell_ohmic_v','pump_mw']
        return {**dict(zip(keys,acc)), 'requested_ac_mw':requested_ac_mw,
                'soc_start':start,'soc_end':self.soc,'tracking_error_mw':requested_ac_mw-acc[0],
                'curtailed_mwh':curtailed,'pump_mwh':acc[-1]*dt_hours,
                'charge_mwh':max(-acc[0],0)*dt_hours,'discharge_mwh':max(acc[0],0)*dt_hours} 
