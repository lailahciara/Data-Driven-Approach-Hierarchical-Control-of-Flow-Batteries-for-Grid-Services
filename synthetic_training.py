"""Synthetic training/holdout only; never label these observations PJM or ISO-NE."""
import numpy as np
import pandas as pd

def make_training_data(train_days=60,test_days=7,seed=42):
    rng=np.random.default_rng(seed); n=(train_days+test_days)*24
    h=np.arange(n); hour=h%24
    load=4242*(.85+.15*np.cos(2*np.pi*(hour-18)/24)+.04*np.sin(2*np.pi*h/168)+rng.normal(0,.015,n)) #equation provided by PJM
    price=40+25*np.cos(2*np.pi*(hour-18)/24) #equation provided by PJM
    timestamps=pd.date_range('2024-01-01',periods=n,freq='h',tz='UTC')
    return pd.DataFrame({'timestamp':timestamps,'actual_mw':load,'da_lmp':price,'rt_lmp':price}), timestamps[train_days*24]
