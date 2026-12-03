"""Synthetic load generation, historical data reading, and 
integrated simulation entry point.

Algorithm is hard-coded for the IEEE 118-bus test case, 
but can be adapted to other networks.

Trained later with Historical data to use NN and predictive control for flow battery dispatch."""

import argparse
from pathlib import Path
from config import SCENARIOS, TRAIN_END
from data_collection.synthetic_generator import generate_synthetic_load
from data_collection.preprocessing import read_market

ROOT = Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode', choices=['synthetic','historical','forecast','integrated'])
    parser.add_argument('--market',choices=['PJM','ISO_NE'])
    parser.add_argument('--csv',type=Path)
    parser.add_argument('--days',type=int,default=2)
    parser.add_argument('--epochs',type=int,default=10)
    parser.add_argument('--grid',action='store_true',help='Also run AC on forecast and actual test profiles')
    parser.add_argument('--bus',type=int,help='Pandapower bus index, zero-based')
    parser.add_argument('--skip-grid',action='store_true',help='Test LSTM/MILP/battery without AC network')
    parser.add_argument('--train-days',type=int,default=60,help='Synthetic LSTM training days')
    a=parser.parse_args()
    if a.days<1 or a.epochs<1: parser.error('days and epochs must be positive')
    if a.mode=='integrated':
        from simulations.integrated import run_integrated
        if a.csv:
            if not a.market: parser.error('--market required for historical input')
            df=read_market(a.csv); cutoff=TRAIN_END; source=a.market
        else:
            from data_collection.synthetic_training import make_training_data
            df,cutoff=make_training_data(a.train_days,max(a.days,7)); source='SYNTHETIC'
        if not a.skip_grid and a.bus is None: parser.error('--bus required for grid integration')
        run_integrated(df,cutoff,ROOT/'results'/'integrated'/source/('component_test' if a.skip_grid else 'grid_run'),
                       a.days,a.epochs,a.bus,a.skip_grid,source)
        return
    if a.mode=='synthetic':
        from simulations.synthetic_simulation import simulate_profile
        for scenario in SCENARIOS:
            out=ROOT/'results'/'synthetic_experiments'/scenario
            profile=generate_synthetic_load(a.days,scenario)
            simulate_profile(profile,out)
            print(out)
        return
    if not a.csv or not a.market: parser.error('--csv and --market required')
    df=read_market(a.csv)
    import pandas as pd
    training=df[df.timestamp<pd.Timestamp(TRAIN_END)]
    test=df[df.timestamp>=pd.Timestamp(TRAIN_END)]
    if training.empty or test.empty: parser.error('Need data on both sides of training cutoff')
    reference=training.actual_mw.mean()
    out=ROOT/'results'/a.market
    out.mkdir(parents=True,exist_ok=True)
    if a.mode=='historical':
        from simulations.historical_simulation import simulate_historical
        simulate_historical(test.head(a.days*24), reference,out/'historical_ac')
    else:
        from forecasting.lstm_model import train_and_predict
        from forecasting.forecast_evaluation import evaluate
        predictions,reference,model=train_and_predict(df,a.epochs)
        model.training_history.to_csv(out/'training_history.csv',index=False)
        predictions.to_csv(out/'forecast_predictions.csv',index=False)
        evaluate(predictions).to_csv(out/'forecast_accuracy.csv',index=False)
        import torch
        torch.save({'state_dict':model.state_dict(),'reference_mw':reference,'normalization':'mw/reference_mw - 1'},out/'lstm.pt')
        if a.grid:
            from simulations.historical_simulation import simulate_historical
            sample=predictions.head(a.days*24)
            simulate_historical(sample,reference,out/'actual_ac')
            simulate_historical(sample,reference,out/'forecast_ac','predicted_mw')
    print(out)

if __name__=='__main__': main()
