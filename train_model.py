import sqlite3
import pandas as pd
import pickle
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier

# Connect to SQLite database
conn = sqlite3.connect("nutriwise.db")
cursor = conn.cursor()

# Fetch user details
query_users = "SELECT email, age, height, weight, goal, activity_level FROM personal_details"
users = pd.read_sql_query(query_users, conn)

# Fetch food details
query_food = "SELECT food_name, calories, proteins, fats, carbs, category FROM food"
food = pd.read_sql_query(query_food, conn)

# Merge data for training (assuming each goal prefers specific food categories)
user_food_data = users.merge(food, how="cross")

# Convert text labels to numbers
goal_mapping = {"weight loss": 0, "muscle gain": 1, "maintain weight": 2}
activity_mapping = {"low": 0, "moderate": 1, "high": 2}

user_food_data["goal"] = user_food_data["goal"].map(goal_mapping)
user_food_data["activity_level"] = user_food_data["activity_level"].map(activity_mapping)

# Features & labels
X = user_food_data[["age", "height", "weight", "goal", "activity_level", "calories", "proteins", "fats", "carbs"]]
y = user_food_data["food_name"]  # Target: Suggested food

# Train/Test split
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Train the Random Forest model
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# Save the model
with open("meal_model.pkl", "wb") as file:
    pickle.dump(model, file)

print("Model trained and saved as meal_model.pkl")

conn.close()
