# Primary Function: Train and test the ML Model, gives out analysis/scoring of the model's performance, and saving the model and dataset for hte web dashboard

import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
import xgboost as xgb
import joblib

print("Starting the Premier League XGBoost Model...")

# 1. Connect and load the multi-team data
TARGET_LEAGUE = "Premier League"
prefix = TARGET_LEAGUE.lower().replace(' ', '_')
db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)

print("Pulling the unified ML dataset from the vault...")
df = pd.read_sql(f'SELECT * FROM "{prefix}_ml_dataset"', engine)

# --- DATA VALIDATION CHECK ---
print(f"\n[DATA CHECK] Total Player-Seasons Loaded: {df.shape[0]}")
print(f"[DATA CHECK] Total Columns: {df.shape[1]}\n")

# 2. Select Features (X) and Target (y)
feature_columns = [
    'Minutes_Played', 
    'Total_Matches_Played',
    'Avg_Rest_Days',
    'Matches_On_Short_Rest',
    'Days_Injured_Previous_Season'
]

for col in feature_columns:
    df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

df.replace([np.inf, -np.inf], 0, inplace=True)

X = df[feature_columns]
y = df['Target_Injured']

# 3. Train/Test Split
print("Splitting data into 80% Training and 20% Testing sets...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

neg_count = (y_train == 0).sum()
pos_count = (y_train == 1).sum()
scale_weight = neg_count / pos_count if pos_count > 0 else 1

# 4. Initialize and Train the XGBoost Model (Hyperparameters Tweaked)
print("Training the XGBoost Algorithm on 10 Premier League teams...")
xgb_model = xgb.XGBClassifier(
    n_estimators=100,      # Increased from 100 (more trees)
    max_depth=4,           # Decreased from 4 (simpler trees to prevent overfitting)
    learning_rate=0.1, 
    scale_pos_weight=scale_weight,
    random_state=42,
    eval_metric='logloss'
)
xgb_model.fit(X_train, y_train)

# 5. Make Predictions
print("Testing the model on unseen data...")
y_pred = xgb_model.predict(X_test)

# 6. Evaluate Results
accuracy = accuracy_score(y_test, y_pred)
print("\n--- MODEL PERFORMANCE ---")
print(f"Overall Accuracy: {accuracy * 100:.2f}%")
print("\nDetailed Classification Report:")
print(classification_report(y_test, y_pred))

# 7. Feature Importance 
print("\n--- DRIVERS OF INJURY (Feature Importance) ---")
importances = xgb_model.feature_importances_
for feature, imp in zip(feature_columns, importances):
    print(f"{feature}: {imp * 100:.2f}%")

# 8. The Business Logic Filter Preview
currently_injured_count = df['Is_Currently_Injured'].sum()
print("\n--- LIVE SYSTEM PREVIEW ---")
print(f"Operational Filter: {currently_injured_count} historical player-seasons have an active injury flag and will be bypassed by the live dashboard.")

print("\nModel training complete.")

# 9. Export for Streamlit Deployment
print("\n--- EXPORTING ARTIFACTS ---")
joblib.dump(xgb_model, 'xgboost_injury_model.pkl')
df.to_csv('premier_league_ml_dataset.csv', index=False)
print("Successfully saved the model and CSV for the web dashboard.")