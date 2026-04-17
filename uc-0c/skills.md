skills:
  - name: load_dataset
    description: Reads the ward budget CSV, validates structure, and identifies all null actual_spend rows.
    input:
      type: string
      format: file_path_to_csv
    output:
      type: dict
      format: {
        "data": list_of_rows,
        "null_rows": [
          {
            "period": string,
            "ward": string,
            "category": string,
            "notes": string
          }
        ]
      }
    error_handling:
      - "If file cannot be read, raise a fatal error and stop execution"
      - "If required columns are missing, raise a schema validation error"
      - "If dataset is empty, raise an error"
      - "Identify all rows where actual_spend is null and return them explicitly"

  - name: compute_growth
    description: Computes period-wise growth for a single ward and category using the specified growth type.
    input:
      type: dict
      format: {
        "data": list_of_rows,
        "ward": string,
        "category": string,
        "growth_type": string  # MoM or YoY
      }
    output:
      type: list
      format: [
        {
          "period": string,
          "ward": string,
          "category": string,
          "actual_spend": float_or_NULL,
          "growth": float_or_NULL,
          "formula": string,
          "note": string
        }
      ]
    error_handling:
      - "If growth_type is missing or not in {MoM, YoY}, refuse computation"
      - "If ward or category does not exist in dataset, raise an error"
      - "If filtered data contains multiple wards or categories, refuse computation"
      - "If actual_spend is null, set growth to NULL and include note from dataset"
      - "If previous period value is null, growth must be NULL with explanation"
      - "If division by zero occurs, set growth to NULL and flag explicitly"