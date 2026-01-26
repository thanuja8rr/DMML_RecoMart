import sys
from sklearn.compose import ColumnTransformer
from sklearn.discriminant_analysis import StandardScaler
from sklearn.preprocessing import OneHotEncoder
import mlflow
import os
from datetime import datetime
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.compose import TransformedTargetRegressor
from sklearn.model_selection import RandomizedSearchCV, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib
import warnings
from sklearn.exceptions import FitFailedWarning

# Suppress noisy sklearn FitFailedWarning (we ensure param grid is compatible below),
# and a couple of known matplotlib/seaborn layout warnings that are benign here.
warnings.filterwarnings("ignore", category=FitFailedWarning)
warnings.filterwarnings("ignore", message="Creating legend with loc=\"best\" can be slow with large amounts of data")
warnings.filterwarnings("ignore", message="Tight layout not applied. The bottom and top margins cannot be made large enough to accommodate all Axes decorations")

# import read_parquet_from_s3 function from data_preparation.src.reader

# Ensure the repository root is on sys.path so `data_preparation` can be imported
# when this script is run directly (e.g. `python ML_MODEL/ml_optimal_price.py`).
# This avoids ModuleNotFoundError when the working directory is not the repo root.
_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

#from data_preparation.src.data_processed import get_dataset
from feature_store.read_features import load_user_features

from pathlib import Path
import mlflow

# -------------------------------
# MLflow setup (Windows-safe)
# -------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MLFLOW_DIR = PROJECT_ROOT / "mlruns"

# Ensure mlruns exists
MLFLOW_DIR.mkdir(parents=True, exist_ok=True)

# Correct file URI for Windows
mlflow.set_tracking_uri(MLFLOW_DIR.as_uri())

# Set experiment ONCE
mlflow.set_experiment("Optimal_Price_Prediction")


if __name__ == "__main__":
    year = datetime.now().strftime("%Y")
    month = datetime.now().strftime("%m")
    day = datetime.now().strftime("%d")
    # Local test / debug only
    # data_customer_details = get_dataset(
    #     bucket="recomart-data-lake",
    #     layer="recomart_batch",
    #     dataset="merged_customer_data",
    #     year=year,
    #     month=month,
    #     day=day,
    #     prefix="merged"
    # )



    #feature_version = os.environ.get("FEATURE_VERSION", "v20260124")
    data_customer_details = load_user_features()

    PLOT_PATH = os.path.join(_repo_root, 'ML_MODEL', 'plots', f"{year}_{month}_{day}")
    os.makedirs(PLOT_PATH, exist_ok=True)
    
    print("---------------Merged Customer Data Info---------------")
    print(data_customer_details.info())
    print("---------------Merged customer data Sample---------------")
    print(data_customer_details.head())
    
    # Do a task for optimal price recommendation
    # For example, we can analyze the price distribution
    print("---------------Price Distribution---------------")
    plt.figure(figsize=(10, 6))
    sns.histplot(data_customer_details['total_spend_x'], bins=30, kde=True)
    plt.title('Total Spend Distribution')
    plt.xlabel('Total Spend')
    plt.ylabel('Frequency')
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, "price_distribution.png"))
    plt.close()
    print(f"Price distribution plot saved to {PLOT_PATH}/price_distribution.png")

    # Further analysis and model building can be done here
    # e.g., clustering customers based on spending patterns, etc.
    # This is just a placeholder for demonstration purposes
    print("Optimal price recommendation analysis completed.")

    # Prepare features and target
    X = data_customer_details.drop(columns=['customer_id', 'total_spend_x', 'total_spend_y'], errors='ignore')
    y = data_customer_details['total_spend_x']

    # Baseline: predict the training mean
    baseline_pred = np.full(shape=len(y), fill_value=y.mean(), dtype=float)
    baseline_mse = mean_squared_error(y, baseline_pred)
    baseline_rmse = np.sqrt(baseline_mse)
    print(f"Baseline (predict mean) RMSE: {baseline_rmse:.4f}")

    # Train/test split (if your problem is time-based, replace with a time split)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    # Feature lists
    num_cols = X_train.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = X_train.select_dtypes(include=['object', 'category', 'string']).columns.tolist()
    print(f"Numeric cols: {num_cols}")
    print(f"Categorical cols: {cat_cols}")

    # Preprocessing pipelines
    num_transform = Pipeline([
        ('imputer', SimpleImputer(strategy='median')),
    ])

    cat_transform = Pipeline([
        ('imputer', SimpleImputer(strategy='constant', fill_value='__MISSING__')),
        # use sparse_output for newer scikit-learn, fall back if unavailable
        ('ohe', OneHotEncoder(handle_unknown='ignore', sparse_output=False)),
    ])

    preprocessor = ColumnTransformer([
        ('num', num_transform, num_cols),
        ('cat', cat_transform, cat_cols),
    ], remainder='drop')

    # Model pipeline wrapped to transform target with log1p to reduce skew
    rf = RandomForestRegressor(random_state=42, n_jobs=-1)
    model_pipeline = Pipeline([
        ('pre', preprocessor),
        ('rf', rf)
    ])

    ttr = TransformedTargetRegressor(regressor=model_pipeline, func=np.log1p, inverse_func=np.expm1)

    # Quick cross-validation to get baseline performance
    cv_scores = cross_val_score(ttr, X_train, y_train, cv=3, scoring='neg_mean_squared_error', n_jobs=-1)
    cv_rmse = np.sqrt(-cv_scores).mean()
    print(f"CV RMSE (3-fold): {cv_rmse:.4f}")

    # Hyperparameter search (small random search)
    param_dist = {
        'regressor__rf__n_estimators': [100, 200, 400],
        'regressor__rf__max_depth': [None, 10, 20],
        'regressor__rf__min_samples_leaf': [1, 2, 4],
        # 'auto' is not valid in newer sklearn; use supported options
        'regressor__rf__max_features': ['sqrt', 'log2', None, 0.5]
    }

    search = RandomizedSearchCV(
        ttr,
        param_distributions=param_dist,
        n_iter=8,
        scoring='neg_mean_squared_error',
        cv=3,
        random_state=42,
        n_jobs=-1,
        verbose=1
    )
    search.fit(X_train, y_train)
    print("Best params:", search.best_params_)
    best = search.best_estimator_

    # Evaluate on test set
    y_pred = best.predict(X_test)
    mse = mean_squared_error(y_test, y_pred)
    rmse = np.sqrt(mse)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    print(f"Test RMSE: {rmse:.4f}")
    print(f"Test MAE: {mae:.4f}")
    print(f"Test R^2: {r2:.4f}")
    print(f"Baseline RMSE: {baseline_rmse:.4f}")
    
    # Save evaluation matrix
    evaluation_df = pd.DataFrame({
    "y_true": y_test,
    "y_pred": y_pred
    })
    
    evaluation_df["error"] = evaluation_df["y_true"] - evaluation_df["y_pred"]
    evaluation_df["abs_error"] = np.abs(evaluation_df["error"])

    os.makedirs(os.path.join(_repo_root, 'evaluation_matrix', 'optimal_price', f"{year}_{month}_{day}"), exist_ok=True)
    evaluation_df.to_csv(os.path.join(_repo_root, 'evaluation_matrix', 'optimal_price', f"{year}_{month}_{day}", 'model_evaluation.csv'), index=False)
    print(f'Saved evaluation matrix to evaluation_matrix/optimal_price/{year}_{month}_{day}/model_evaluation.csv')

    #Log model metadata + evaluation to MLflow
    if mlflow.active_run():
        mlflow.end_run()
    
    with mlflow.start_run(run_name="Price_Regression_Model"):
        mlflow.log_param("model_type", "RandomForestRegressor")
        for param, value in search.best_params_.items():
            mlflow.log_param(param, value)

        mlflow.log_metric("test_rmse", rmse)
        mlflow.log_metric("test_mae", mae)
        mlflow.log_metric("test_r2", r2)

        mlflow.sklearn.log_model(best, "optimal_price_model")

        mlflow.log_text(
            f"""Model Performance Report
            --------------------------
            Model Type: RandomForestRegressor
            Test RMSE: {rmse:.4f}
            Test MAE:  {mae:.4f}
            Test R^2:  {r2:.4f}
            Baseline RMSE: {baseline_rmse:.4f}
            """,
            artifact_file="optimal_price_performance_report.txt"
        )

    # Diagnostic plots
    os.makedirs(os.path.join(_repo_root, 'ML_MODEL', 'plots'), exist_ok=True)
    plt.figure(figsize=(6,6))
    plt.scatter(y_test, y_pred, alpha=0.3)
    mn, mx = min(y_test.min(), y_pred.min()), max(y_test.max(), y_pred.max())
    plt.plot([mn, mx], [mn, mx], 'r--')
    plt.xlabel('y_true')
    plt.ylabel('y_pred')
    plt.title('Predicted vs True')
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, 'pred_vs_true.png'))
    plt.close()

    plt.figure(figsize=(6,4))
    res = y_test - y_pred
    plt.hist(res, bins=50)
    plt.title('Residuals')
    plt.tight_layout()
    plt.savefig(os.path.join(PLOT_PATH, 'residuals.png'))
    plt.close()

    # Save best model
    os.makedirs(os.path.join(_repo_root, 'models', f"{year}_{month}_{day}"), exist_ok=True)
    joblib.dump(best, os.path.join(_repo_root, 'models', f"{year}_{month}_{day}", 'best_price_model.joblib'))
    print(f'Saved best model to models/{year}_{month}_{day}/best_price_model.joblib')
    
    #predict the price for a sample input
    sample_input = X_test.iloc[0:1]
    predicted_price = best.predict(sample_input)
    print(f"Predicted optimal price for sample input:\n{predicted_price}")

