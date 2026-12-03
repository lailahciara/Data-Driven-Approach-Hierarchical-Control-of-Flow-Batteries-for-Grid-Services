import numpy as np
import pandas as pd

def generate_synthetic_load(days=2, scenario='normal', seed=42):# days of stimulation, seed for reproducibility, scenario for different load profiles
    #Controlled assumptions, not measured market data
    rng = np.random.default_rng(seed) #random number generator for reproducibility
    hour = np.arange(days * 24)
    factor = 0.85 + 0.15*np.cos(2*np.pi*(hour % 24-18)/24) #measured daily load profile, peak at 6pm, min at 6am
    factor += rng.normal(0, 0.015, len(hour)) #add random noise
    if scenario == 'low_demand':
        factor *= 0.8
    elif scenario == 'high_demand':
        factor *= 1.2
    elif scenario == 'disturbance':
        factor[hour % 24 == 15] *= 1.25 #simulate a sudden spike in demand at 3pm
    elif scenario != 'normal':
        raise ValueError('Unknown scenario') 
    return pd.DataFrame({'hour':hour, 'load_multiplier':factor,
                         'scenario':scenario}) #label the scenario for clarity
