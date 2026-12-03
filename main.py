"""ALLILUYA full research run.

analysis_pipeline.py is retained as the existing source-data extraction stage.
reporting.py then computes the 55-metric layer and relationship analyses.
"""

import analysis_pipeline
import reporting


if __name__ == "__main__":
    reporting.generate_reports()