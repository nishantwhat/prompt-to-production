import argparse
import pandas as pd
import sys

def load_dataset(file_path):
    try:
        df = pd.read_csv(file_path)
        return df
    except Exception as e:
        raise ValueError(f"File read failure: {e}")

def validate_schema(df):
    required_columns = ['period', 'ward', 'category', 'budgeted_amount', 'actual_spend', 'notes']
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    return df

def filter_data(df, ward, category):
    filtered_df = df[(df['ward'] == ward) & (df['category'] == category)].copy()
    if filtered_df.empty:
        raise ValueError("Empty filtered dataset")
    
    unique_wards = filtered_df['ward'].unique()
    unique_categories = filtered_df['category'].unique()
    
    if len(unique_wards) > 1 or len(unique_categories) > 1:
        raise ValueError("Multiple wards/categories detected")
        
    return filtered_df

def compute_growth(df, growth_type):
    if growth_type not in ['MoM', 'YoY']:
        raise ValueError("Invalid growth-type")
        
    df = df.sort_values(by='period').reset_index(drop=True)
    
    growth_list = []
    formula_list = []
    
    for i in range(len(df)):
        current_val = df.loc[i, 'actual_spend']
        
        if i == 0:
            growth_list.append(None)
            formula_list.append("NULL (first period)")
            continue
            
        if pd.isna(current_val):
            growth_list.append(None)
            formula_list.append("NULL (actual_spend missing)")
            continue
            
        prev_val = df.loc[i-1, 'actual_spend']
        
        if pd.isna(prev_val):
            growth_list.append(None)
            formula_list.append("NULL (previous value missing)")
            continue
            
        if prev_val == 0:
            growth_list.append(None)
            formula_list.append("NULL (previous value zero)")
            continue
            
        growth = ((current_val - prev_val) / prev_val) * 100
        growth_list.append(round(growth, 2))
        formula_list.append(f"(({current_val} - {prev_val}) / {prev_val}) * 100")
        
    df['Growth (%)'] = growth_list
    df['Formula'] = formula_list
    
    return df

def format_output(result):
    headers = ['Ward', 'Category', 'Period', 'Actual Spend', 'Growth (%)', 'Formula', 'Note']
    print(f"{headers[0]:<15} | {headers[1]:<15} | {headers[2]:<10} | {headers[3]:<15} | {headers[4]:<12} | {headers[5]:<35} | {headers[6]:<20}")
    print("-" * 140)
    for _, row in result.iterrows():
        ward = str(row['ward'])
        category = str(row['category'])
        period = str(row['period'])
        
        actual_spend = row['actual_spend']
        actual_spend_str = "NULL" if pd.isna(actual_spend) else str(actual_spend)
        
        growth = row['Growth (%)']
        growth_str = "NULL" if pd.isna(growth) else f"{growth:.2f}"
        
        formula = str(row['Formula'])
        
        note = row['notes']
        note_str = "NULL" if pd.isna(note) else str(row['notes'])
        
        print(f"{ward:<15} | {category:<15} | {period:<10} | {actual_spend_str:<15} | {growth_str:<12} | {formula:<35} | {note_str:<20}")

def main():
    parser = argparse.ArgumentParser(description="Ward-level Growth Computation System")
    parser.add_argument('--file', required=True, help='path to CSV')
    parser.add_argument('--ward', required=True, help='Ward name')
    parser.add_argument('--category', required=True, help='Category name')
    parser.add_argument('--growth-type', required=True, help='MoM or YoY')
    
    try:
        args = parser.parse_args()
    except SystemExit:
        sys.exit(1)
        
    try:
        df = load_dataset(args.file)
        df = validate_schema(df)
        df = filter_data(df, args.ward, args.category)
        result = compute_growth(df, args.growth_type)
        format_output(result)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
