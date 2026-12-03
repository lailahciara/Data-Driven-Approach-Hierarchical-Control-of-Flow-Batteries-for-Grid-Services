"""Plot actual ASCEND integrated-run CSV outputs"""
from pathlib import Path
import argparse
import pandas as pd
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', type=Path, default=Path('results/integrated/SYNTHETIC/component_test'))
    args = parser.parse_args()
    run = args.run
    df = pd.read_csv(run / 'battery_hourly.csv')
    history = pd.read_csv(run / 'training_history.csv')
    figures = run / 'figures'
    figures.mkdir(parents=True, exist_ok=True)
    hour = range(len(df))

    def save(name, xlabel, ylabel, title):
        plt.xlabel(xlabel)
        plt.ylabel(ylabel)
        plt.title(title)
        plt.grid(alpha=0.25)
        plt.legend()
        plt.tight_layout()
        plt.savefig(figures / name, dpi=300, bbox_inches='tight')
        plt.close()

    plt.figure(figsize=(10, 4))
    plt.plot(hour, df['actual_mw'], label='Synthetic actual demand')
    plt.plot(hour, df['predicted_mw'], '--', label='LSTM forecast')
    plt.plot(hour, df['persistence_mw'], ':', label='Persistence')
    save('01_demand_forecast.png', 'Simulation hour', 'Demand (MW)', 'Demand forecast comparison')

    plt.figure(figsize=(10, 4))
    plt.step(hour, df['requested_ac_mw'], where='post', label='Requested AC power')
    plt.step(hour, df['actual_ac_mw'], where='post', linestyle='--', label='Delivered AC power')
    plt.axhline(0, linewidth=0.7)
    save('02_power_tracking.png', 'Simulation hour', 'AC power (MW)', 'Flow battery power tracking')

    plt.figure(figsize=(10, 4))
    soc = [df['soc_start'].iloc[0], *df['soc_end']]
    plt.plot(range(len(soc)), [100*s for s in soc], label='Chemical SOC')
    plt.axhline(10, linestyle='--', label='Assumed lower limit')
    plt.axhline(90, linestyle=':', label='Assumed upper limit')
    plt.ylim(0, 100)
    save('03_soc.png', 'Elapsed time (hours)', 'SOC (%)', 'Battery state of charge')

    plt.figure(figsize=(8, 4))
    plt.plot(history['epoch'], history['training_mse_normalized'], marker='o', label='Training MSE')
    save('04_training_loss.png', 'Epoch', 'Normalized MSE', 'LSTM training loss')

    plt.figure(figsize=(10, 4))
    plt.bar(hour, df['curtailed_mwh'], label='Curtailed energy')
    save('05_curtailment.png', 'Simulation hour', 'Energy (MWh)', 'Battery energy curtailment per hour')

    plt.figure(figsize=(10, 4))
    plt.plot(hour, df['settlement_revenue_usd'].cumsum(), label='Cumulative gross settlement revenue')
    save('06_revenue.png', 'Simulation hour', 'Revenue (USD)', 'Simulated gross settlement revenue')
    print(f'Saved six figures to {figures.resolve()}')

if __name__ == '__main__':
    main()
