"""Metrics for evaluating battery and grid performance.
Tests the flow battery's ability to track requested power, 
and the grid's ability to converge and remain feasible."""
import numpy as np

def battery_metrics(df):
    req=df.requested_ac_mw.abs().sum() # hourly energy magnitudes
    active=df.requested_ac_mw.abs()>1e-6
    error=df.tracking_error_mw.abs()
    # Explicit provisional criterion: 0.1 MW or 5% of request, whichever larger.
    tracked=error<=np.maximum(.1,.05*df.requested_ac_mw.abs())
    return {'hours':len(df),'active_request_hours':int(active.sum()),
            'active_tracking_success_pct':100*tracked[active].mean() if active.any() else np.nan,
            'tracking_mae_mw':error.mean(),'tracking_rmse_mw':np.sqrt((error**2).mean()),
            'delivery_magnitude_pct':100*(1-df.curtailed_mwh.sum()/req) if req>0 else np.nan,
            'requested_abs_mwh':req,'curtailed_mwh':df.curtailed_mwh.sum(),'pump_mwh':df.pump_mwh.sum(),
            'settlement_revenue_usd':df.settlement_revenue_usd.sum(),
            'soc_initial':df.soc_start.iloc[0],'soc_final':df.soc_end.iloc[-1]}

def grid_metrics(df):
    cols=['voltage_violations','generator_p_violations','slack_p_violations','line_overloads_as_provided','transformer_overloads_as_provided']
    converged=df.converged.eq(True); feasible=converged.copy()
    for c in cols:
        feasible &= df[c].eq(0) if c in df else False
    return {'hours':len(df),'convergence_pct':100*converged.mean(),'monitored_feasible_pct':100*feasible.mean()}
