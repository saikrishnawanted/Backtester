
import zipfile
import pandas as pd
import glob
import os
import re
from io import BytesIO

# Configuration
SOURCE_DIR = r"c:/Users/Sai/Documents/Trading/Data/Data/Sep"
OUTPUT_DIR = os.path.join(SOURCE_DIR, "Compiled")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def process_zips():
    zip_files = glob.glob(os.path.join(SOURCE_DIR, "*.zip"))
    
    # Structure: { IndexName: [DataFrame_chunk1, DataFrame_chunk2, ...] }
    # To avoid memory explosion, we might need to process iteratively or dump to temporary parquet files.
    # Given 1 second data, it can be large. Let's try to aggregate in memory per Index if RAM permits, 
    # or append to parquet.
    # For simplicity, we'll try collecting all chunks for an index and then concat.
    
    data_by_index = {} 
    
    print(f"Found {len(zip_files)} zip files.")
    
    for zf_path in zip_files:
        print(f"Processing {os.path.basename(zf_path)}...")
        try:
            with zipfile.ZipFile(zf_path, 'r') as z:
                # Filter for CSVs
                csv_files = [f for f in z.namelist() if f.endswith('.csv') and '__MACOSX' not in f]
                
                for csv_file in csv_files:
                    # Path example: OneSecondData[...]/NIFTY/NIFTY 50.csv
                    # We want to extract 'NIFTY' as the Index category
                    
                    parts = csv_file.split('/')
                    # Assume structure: RootFolder / IndexName / Ticker.csv
                    if len(parts) >= 2:
                        # Index is typically the directory containing the file
                        # Iterate backwards? 
                        # In the example 'OneSecondData/NIFTY/file.csv', Index is parts[-2]
                        index_name = parts[-2]
                        filename = parts[-1] 
                        ticker_name = os.path.splitext(filename)[0]
                        if ticker_name == "NIFTY 50":
                            ticker_name = "NIFTY"
                        
                        try:
                            content = z.read(csv_file)
                            df = pd.read_csv(BytesIO(content))
                            
                            # Standardize Columns
                            # Source: Timestamp, Open, High, Low, Close, Volume, OI
                            # Target: Ticker, Date/Time, Open, High, Low, Close, Volume, Open Interest
                            
                            rename_map = {
                                'Timestamp': 'Date/Time',
                                'OI': 'Open Interest'
                            }
                            df.rename(columns=rename_map, inplace=True)
                            
                            # Add Ticker column
                            df.insert(0, 'Ticker', ticker_name)
                            
                            # Ensure we have required columns
                            required_cols = ['Ticker', 'Date/Time', 'Open', 'High', 'Low', 'Close', 'Volume', 'Open Interest']
                            
                            # In case source has different casing or missing cols
                            for col in required_cols:
                                if col not in df.columns:
                                    if col == 'Open Interest' and 'OI' in df.columns: # handled by rename
                                        pass
                                    else:
                                        # If missing, init with 0?
                                        # df[col] = 0
                                        pass 
                            
                            # Select only required cols to keep it clean, if they exist
                            cols_to_keep = [c for c in required_cols if c in df.columns]
                            df = df[cols_to_keep]
                            
                            if index_name not in data_by_index:
                                data_by_index[index_name] = []
                            data_by_index[index_name].append(df)
                            
                        except Exception as e:
                            print(f"Error reading {csv_file}: {e}")
                            
        except Exception as e:
            print(f"Failed to read zip {zf_path}: {e}")

    # Compile and Save
    print("Compiling data...")
    for index_name, dfs in data_by_index.items():
        if not dfs:
            continue
        
        print(f"Merging {index_name} ({len(dfs)} files)...")
        combined_df = pd.concat(dfs, ignore_index=True)
        
        # Sort by Date/Time
        if 'Date/Time' in combined_df.columns:
            combined_df['Date/Time'] = pd.to_datetime(combined_df['Date/Time'])
            combined_df.sort_values(by=['Ticker', 'Date/Time'], inplace=True)
            
        output_path = os.path.join(OUTPUT_DIR, f"{index_name}.parquet")
        combined_df.to_parquet(output_path, index=False)
        print(f"Saved {output_path}")

if __name__ == "__main__":
    process_zips()
