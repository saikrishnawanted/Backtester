import sys
import traceback

try:
    import pandas
    print("Pandas imported successfully:", pandas.__version__)
except Exception as e:
    print("Error importing pandas:")
    traceback.print_exc()
    sys.exit(1)

try:
    from data_loader import DataLoader
    print("DataLoader imported successfully")
except Exception as e:
    print("Error importing data_loader:")
    traceback.print_exc()
    sys.exit(1)

try:
    from backtest_engine import BacktestEngine
    print("BacktestEngine imported successfully")
except Exception as e:
    print("Error importing backtest_engine:")
    traceback.print_exc()
    sys.exit(1)

print("All imports successful!")
