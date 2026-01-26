import sys
import pip
from sklearn.compose import ColumnTransformer
from sklearn.discriminant_analysis import StandardScaler
from sklearn.preprocessing import OneHotEncoder
import yaml
import os
from datetime import datetime
from .data_processed import get_dataset
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from .reader import read_parquet_from_s3
from .transformer import (
    write_parquet_to_s3
)

from .runner import (
    load_yaml,
    build_merged_target_prefix
)

if __name__ == "__main__":
    print("---------upload merged dataset on AWS---------")
    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src'))
    merged_customer_data = pd.read_csv(os.path.join(project_root, "data/merged_data", f"{year}_{month}_{day}", "merged_customer_data.csv"))
    target_prefix = build_merged_target_prefix("merged_customer_data", year, month, day)
    write_parquet_to_s3(merged_customer_data, bucket="recomart-data-lake", target_prefix=target_prefix)