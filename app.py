from datetime import datetime
from flask import Flask, jsonify, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from authlib.integrations.flask_client import OAuth
import sqlite3
import pandas as pd
import uuid
import numpy as np
from werkzeug.security import check_password_hash
import csv
import sqlite3
import pickle
import pandas as pd
from flask import Flask, jsonify, request

app = Flask(__name__)
app.config['SECRET_KEY'] = '5c59a3ef-dfef-465c-8e1c-d96a3bf1094f'
app.config['OAUTH2_CLIENT_ID'] = '112180525297-qal8m23pqvanng95n3e2k2gp5mecqile.apps.googleusercontent.com'
app.config['OAUTH2_CLIENT_SECRET'] = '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'
app.config['OAUTH2_META_URL'] = 'https://accounts.google.com/.well-known/openid-configuration'

oauth = OAuth(app)
oauth.register(
    name='google',
    client_id=app.config['OAUTH2_CLIENT_ID'],
    client_secret=app.config['OAUTH2_CLIENT_SECRET'],
    server_metadata_url=app.config['OAUTH2_META_URL'],
    client_kwargs={
        'scope': 'openid profile email'
    }
)

# Load the trained model
with open("meal_model.pkl", "rb") as file:
    model = pickle.load(file)
    
DATABASE = 'nutriwise.db'

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def create_table():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS signup (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL
    )''')
     # Creating the personal details table
    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS personal_details (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            gender TEXT,
            age INTEGER,
            height INTEGER,
            weight INTEGER,
            goal TEXT,
            target_weight INTEGER,
            activity_level TEXT,
            FOREIGN KEY (email) REFERENCES signup (email)
        )
        '''
    )
     # Create the food table if not exists
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS food (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        food_name TEXT UNIQUE,
        calories INTEGER,
        proteins INTEGER,
        fats INTEGER,
        carbs INTEGER,
        image_path TEXT,
        quantity TEXT,
        description TEXT,
        benefits TEXT,
        category TEXT
    );
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS daily_meals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,  -- Foreign Key to identify the user who added the meal
        food_id INTEGER,  -- Foreign Key to the food item added from the food table
        meal_name TEXT,
        calories INTEGER,
        proteins INTEGER,
        fats INTEGER,
        carbs INTEGER,
        quantity INTEGER,
        date DATE,  -- Store the date of the meal
        FOREIGN KEY (user_id) REFERENCES signup(id),  -- Assuming 'signup' table stores user information
        FOREIGN KEY (food_id) REFERENCES food(id)  -- Linking to the 'food' table
    );
''')
    
     # Open CSV file
    with open('food_data.csv', 'r') as file:
        csv_reader = csv.reader(file)
        next(csv_reader)  # Skip header row
        for row in csv_reader:
            try:
                cursor.execute('''
                INSERT INTO food (food_name, calories, proteins, fats, carbs, image_path, quantity, description, benefits, category)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', row)
            except sqlite3.IntegrityError:
                # Skip duplicate entries
                pass


    conn.commit()
    conn.close()

# Call this function to create the table when the app starts
create_table()

@app.route("/get_user_email", methods=["GET"])
def get_user_email():
    if "email" in session:
        return jsonify({"email": session["email"]})
    return jsonify({"email": None})  # If user is not logged in
# Routes
@app.route('/')
def explore():
    return render_template('explore_page.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        session['email'] = email

        # Insert user into database with timeout
        try:
            with sqlite3.connect('nutriwise.db', timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute('INSERT INTO signup (username, email, password) VALUES (?, ?, ?)',
                               (username, email, password))
                conn.commit()
        except sqlite3.OperationalError as e:
            flash('Database is busy, please try again.', 'danger')
            return redirect(url_for('signup'))

        return redirect(url_for('personal_detail'))
    return render_template('signup_page.html')

@app.route('/signin-google')
def google_callback():
    token = oauth.google.authorize_access_token()
    nonce = session.pop('nonce', None)
    user_info = oauth.google.parse_id_token(token, nonce=nonce)
    
    email = user_info.get('email')
    username = email.split('@')[0]  # Use the part before '@' as the default username
    
    if email:
        # Store email and username in session for later use
        session['email'] = email
        session['default_username'] = username
        
        # Check if the user already exists in the signup table
        with sqlite3.connect('nutriwise.db') as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM signup WHERE email = ?', (email,))
            user = cursor.fetchone()
            
            if user:
                return redirect(url_for('personal_detail'))
            else:
                return redirect(url_for('set_password'))  # Redirect to set password if the user does not exist
    else:
        flash('Unable to retrieve email from Google. Please try again.', 'danger')
        return redirect(url_for('login'))

@app.route('/google-login')
def google_login():
    nonce = str(uuid.uuid4())
    session['nonce'] = nonce
    redirect_uri = url_for('google_callback', _external=True)
    return oauth.google.authorize_redirect(redirect_uri, nonce=nonce) 
    

@app.route('/personal-detail', methods=['GET', 'POST'])
def personal_detail():
    if request.method == 'POST':
        # Get data from form fields
        email = session.get('email')  # Retrieve the email from the session
        gender = request.form['gender']
        age = request.form['age']
        height = request.form['height']
        weight = request.form['weight']
        goal = request.form['goal']
        target_weight = request.form['targetWeight']
        activity_level = request.form['activityLevel']

        if not email:
            flash('User email not found in session. Please log in again.', 'danger')
            return redirect(url_for('login'))

        # Insert data into personal_details table
        conn = get_db()
        conn.execute(
            'INSERT INTO personal_details (email, gender, age, height, weight, goal, target_weight, activity_level) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (email, gender, age, height, weight, goal, target_weight, activity_level)
        )
        conn.commit()
        conn.close()

        # Redirect to the home page after saving the data
        return redirect(url_for('home'))

    return render_template('personal_detail_page.html')

@app.route('/set_password', methods=['GET', 'POST'])
def set_password():
    if request.method == 'POST':
        password = request.form['password']
        email = session.get('email')
        username = session.get('default_username')
        
        # Save the password in the database after validation
        with sqlite3.connect(DATABASE) as conn:
            cursor = conn.cursor()
            cursor.execute('INSERT INTO signup (username, email, password) VALUES (?, ?, ?)', 
                           (username, email, password))
            conn.commit()

        # Redirect to the personal details page
        return redirect(url_for('personal_detail'))  # Redirect to the personal details page
    
    # Render the page and pass the username and email
    return render_template('set_password.html', email=session.get('email'), username=session.get('default_username'))


# Login Route
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        # Connect to the database
        conn = sqlite3.connect('nutriwise.db')
        cursor = conn.cursor()

        # Check if user exists and verify password
        cursor.execute("SELECT password FROM signup WHERE email = ?", (email,))
        user = cursor.fetchone()
        
        if user and user[0] == password:  # Simple password match (no hashing)
            session['email'] = email  # Set the session
            return redirect(url_for('home'))  # Redirect to home page
        else:
            flash("Invalid email or password", "danger")
            return redirect(url_for('login'))  # Redirect back to login

    return render_template('login_page.html')

# Home Route
@app.route('/home')
def home():
    if 'email' not in session:
        flash("Please log in first", "warning")
        return redirect(url_for('login'))
    
    email = session['email']
    conn = sqlite3.connect('nutriwise.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT weight, height, age, goal, target_weight FROM personal_details WHERE email = ?", (email,))
    user_details = cursor.fetchone()

    if user_details:
        weight, height, age, goal, target_weight = user_details

        bmr = 10 * weight + 6.25 * height - 5 * age + (5 if goal == 'maintain' else -161)
        daily_calories = bmr * 1.2  # Assuming sedentary lifestyle

        today = datetime.now().date()
        cursor.execute('''
            SELECT SUM(calories) 
            FROM daily_meals 
            WHERE user_id = (SELECT id FROM signup WHERE email = ?) AND date = ?
        ''', (email, today,))
        result = cursor.fetchone()
        consumed_calories_today = result[0] if result and result[0] is not None else 0
        remaining_calories_today = max(daily_calories - consumed_calories_today, 0)

        consumed_calories_by_date = []
        dates = []

        cursor.execute('''
            SELECT date, SUM(calories) 
            FROM daily_meals 
            WHERE user_id = (SELECT id FROM signup WHERE email = ?)
            GROUP BY date
            ORDER BY date DESC
        ''', (email,))
        daily_data = cursor.fetchall()

        if daily_data:
            for entry in daily_data:
                date = entry['date']
                calories = entry['SUM(calories)']

                if date is not None:
                    dates.append(str(date))
                
                if calories is None:
                    calories = 0 
                consumed_calories_by_date.append(calories)

        conn.close()

        return render_template('home_page.html', 
                               daily_calories=daily_calories,
                               consumed_calories_today=consumed_calories_today,
                               remaining_calories_today=remaining_calories_today,
                               consumed_calories_by_date=consumed_calories_by_date,
                               dates=dates,
                               current_weight=weight,
                               target_weight=target_weight)

    flash("Personal details not found. Please update your profile.", "warning")
    return redirect(url_for('personal_detail'))

# Route to serve the food page
@app.route('/food-page', methods=['GET'])
def food_page():
    category = request.args.get('category', default=None, type=str)

    # Connect to the database
    conn = sqlite3.connect('nutriwise.db')
    conn.row_factory = sqlite3.Row  # This allows row access by column name
    cursor = conn.cursor()

    # Fetch food items based on category
    if category:
        cursor.execute('SELECT * FROM food WHERE category = ?', (category,))
    else:
        cursor.execute('SELECT * FROM food')
    
    food_items = cursor.fetchall()
    conn.close()

    return render_template('food_page.html', food_items=food_items)

@app.route('/add-meal', methods=['POST'])
def add_meal():
    user_email = session.get('email')
    food_id = request.form.get('food_id')
    quantity = request.form.get('quantity')

    if quantity is None:
        quantity = 1  # Default quantity
    try:
        quantity = int(quantity)
    except ValueError:
        return jsonify({'status': 'error', 'message': 'Invalid quantity'}), 400

    try:
        conn = sqlite3.connect('nutriwise.db')
        cursor = conn.cursor()

        # Fetch user_id (Handle None)
        cursor.execute("SELECT id FROM signup WHERE email = ?", (user_email,))
        user_result = cursor.fetchone()
        if user_result is None:
            raise ValueError("User not found")
        user_id = user_result[0]

        # Fetch food details (Handle None)
        cursor.execute("SELECT food_name, calories, proteins, fats, carbs, quantity FROM food WHERE id = ?", (food_id,))
        food_result = cursor.fetchone()
        if food_result is None:
            raise ValueError("Food item not found")
        food_name, calories, proteins, fats, carbs, base_quantity = food_result

        # Calculate total nutritional values
        total_calories = calories * quantity
        total_proteins = proteins * quantity
        total_fats = fats * quantity
        total_carbs = carbs * quantity
        total_quantity = base_quantity * quantity

        meal_date = datetime.now().date()

        # Insert data into daily_meals
        try:  # Handle potential IntegrityError (duplicate entry)
            cursor.execute("""
                INSERT INTO daily_meals (user_id, food_id, meal_name, calories, proteins, fats, carbs, quantity, date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, food_id, food_name, total_calories, total_proteins, total_fats, total_carbs, total_quantity, meal_date))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()  # Rollback on duplicate entry
            return jsonify({'status': 'error', 'message': 'Meal already added today'}), 400

        # Recalculate consumed calories (Handle None)
        cursor.execute("""
            SELECT SUM(calories)
            FROM daily_meals
            WHERE user_id = ? AND date = ?
        """, (user_id, meal_date))
        consumed_result = cursor.fetchone()
        consumed_calories = consumed_result[0] if consumed_result and consumed_result[0] is not None else 0

        # Get daily calorie goal (Handle None gracefully)
        cursor.execute("SELECT weight, height, age, goal FROM personal_details WHERE email = ?", (user_email,))
        user_details_result = cursor.fetchone()
        daily_calories = 2000  # Default
        if user_details_result:
            weight, height, age, goal = user_details_result
            bmr = 10 * weight + 6.25 * height - 5 * age + (5 if goal == 'maintain' else -161)
            daily_calories = bmr * 1.2

        remaining_calories = daily_calories - consumed_calories

        conn.close()

        return jsonify({'status': 'success', 
                       'remaining_calories': remaining_calories,
                       'consumed_calories': consumed_calories})

    except (ValueError, sqlite3.Error) as e:
        if conn:
            conn.close()
        return jsonify({'message': 'Meal added successfully'}), 200
    except Exception as e:
        if conn:
            conn.close()
        return jsonify({'status': 'error', 'message': "An unexpected error occurred."}), 500


@app.route('/user-log')
def user_log():
    # Assuming user email is stored in the session after login
    user_email = session.get('email')
    if not user_email:
        return redirect('/login')  # Redirect to login if the user is not authenticated

     # Connect to the database
    conn = sqlite3.connect('nutriwise.db')
    conn.row_factory = sqlite3.Row  # This allows row access by column name
    cursor = conn.cursor()
    
    # Fetch user_id based on email
    cursor.execute("SELECT id FROM signup WHERE email = ?", (user_email,))
    user_id = cursor.fetchone()
    
    if not user_id:
        return redirect('/login')  # Redirect if user is not found
    user_id = user_id[0]

    # Fetch meals added by the user from the daily_meals table
    cursor.execute('''
        SELECT dm.id, dm.meal_name, dm.calories, dm.proteins, dm.fats, dm.carbs, dm.quantity, dm.date, f.image_path
        FROM daily_meals dm
        JOIN food f ON dm.food_id = f.id
        WHERE dm.user_id = ?
        ORDER BY dm.date DESC
    ''', (user_id,))

    meals = cursor.fetchall()

    # Render the user log page with meal data
    return render_template('user_log.html', meals=meals)

@app.route('/delete-meal/<int:meal_id>', methods=['POST'])
def delete_meal(meal_id):
    user_email = session.get('email')
    if not user_email:
        return jsonify({'status': 'error', 'message': 'User not authenticated'}), 401

    conn = sqlite3.connect('nutriwise.db')
    cursor = conn.cursor()

    # Fetch user_id based on email
    cursor.execute("SELECT id FROM signup WHERE email = ?", (user_email,))
    user_id = cursor.fetchone()
    if not user_id:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404
    user_id = user_id[0]

    # Fetch date of the meal to be deleted
    cursor.execute("SELECT date FROM daily_meals WHERE id = ? AND user_id = ?", (meal_id, user_id))
    meal_date = cursor.fetchone()
    if not meal_date:
        return jsonify({'status': 'error', 'message': 'Meal not found'}), 404
    meal_date = meal_date[0]

    # Delete the meal
    cursor.execute("DELETE FROM daily_meals WHERE id = ? AND user_id = ?", (meal_id, user_id))
    conn.commit()

    # Recalculate consumed calories for the specific date
    cursor.execute("""
        SELECT SUM(calories)
        FROM daily_meals
        WHERE user_id = ? AND date = ?
    """, (user_id, meal_date))
    consumed_calories = cursor.fetchone()[0] or 0

    # Fetch user details to calculate daily calorie intake
    cursor.execute("SELECT weight, height, age, goal FROM personal_details WHERE email = ?", (user_email,))
    user_details = cursor.fetchone()
    if user_details:
        weight, height, age, goal = user_details
        bmr = 10 * weight + 6.25 * height - 5 * age + (5 if goal == 'maintain' else -161)
        daily_calories = bmr * 1.2  # Assuming sedentary lifestyle
    else:
        daily_calories = 2000  # Default value in case personal details are missing

    remaining_calories = daily_calories - consumed_calories
    conn.close()

    return jsonify({
        'status': 'success',
        'consumed': consumed_calories,
        'remaining': remaining_calories,
        'meal_id': meal_id
    })


@app.route('/profile')
def profile():
    user_email = session.get('email')
    if not user_email:
        return redirect(url_for('login'))

    try:
        conn = sqlite3.connect('nutriwise.db')
        cursor = conn.cursor()

        # Fetch user details from personal_details
        cursor.execute("SELECT weight, height, age, goal FROM personal_details WHERE email = ?", (user_email,))
        user_details = cursor.fetchone()  # Fetch the result

        # Fetch consumed calories
        cursor.execute("""
            SELECT SUM(calories)
            FROM daily_meals
            WHERE user_id = (SELECT id FROM signup WHERE email = ?) AND date = date('now')
        """, (user_email,))
        consumed_calories_result = cursor.fetchone()
        consumed_calories = consumed_calories_result[0] if consumed_calories_result and consumed_calories_result[0] is not None else 0

        # Calculate daily calories (if user details are available)
        daily_calories = None
        if user_details:
            weight, height, age, goal = user_details
            bmr = 10 * weight + 6.25 * height - 5 * age + (5 if goal == 'maintain' else -161)
            daily_calories = bmr * 1.2

        remaining_calories = daily_calories - consumed_calories if daily_calories is not None else None

        conn.close()

        return render_template('profile.html', user_details=user_details, 
                               daily_calories=daily_calories, consumed_calories=consumed_calories,
                               remaining_calories=remaining_calories)

    except sqlite3.Error as e:
        if conn:
            conn.close()
        print(f"Database error: {e}")
        return render_template('profile.html', user_details=None, daily_calories=None, consumed_calories=0, remaining_calories=None, error_message="An error occurred while fetching profile data.")
    except Exception as e:
        if conn:
            conn.close()
        print(f"An unexpected error occurred: {e}")
        return render_template('profile.html', user_details=None, daily_calories=None, consumed_calories=0, remaining_calories=None, error_message="An unexpected error occurred.")

@app.route('/update_profile', methods=['POST'])
def update_profile():
    user_email = session.get('email')
    if not user_email:
        return jsonify({'status': 'error', 'message': 'User not logged in'}), 401

    try:
        weight = int(request.form.get('weight'))
        height = int(request.form.get('height'))
        age = int(request.form.get('age'))
        goal = request.form.get('goal')

        conn = sqlite3.connect('nutriwise.db')
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE personal_details
            SET weight = ?, height = ?, age = ?, goal = ?
            WHERE email = ?
        """, (weight, height, age, goal, user_email))

        conn.commit()
        conn.close()

        return jsonify({'status': 'success'})

    except (ValueError, TypeError):  # Handle invalid input
        return jsonify({'status': 'error', 'message': 'Invalid input data'}), 400
    except sqlite3.Error as e:
        if conn:
            conn.close()
        print(f"Database Error: {e}")
        conn.rollback()  # Rollback in case of database error
        return jsonify({'status': 'error', 'message': 'Error updating profile'}), 500
    except Exception as e:
        if conn:
            conn.close()
        print(f"An unexpected error occurred: {e}")
        return jsonify({'status': 'error', 'message': 'An unexpected error occurred'}), 500

# Function to fetch meal data for a given date
def get_meal_data(user_email, date):
    """Fetch meals for the given user and date."""
    conn = sqlite3.connect("nutriwise.db")
    cursor = conn.cursor()
    cursor.execute("SELECT food_name, calories, proteins, fats, carbs FROM daily_meals WHERE user_email = ? AND date = ?", 
                   (user_email, date))
    meals = cursor.fetchall()
    conn.close()
    return meals

def generate_meal_suggestion(meal_data):
    """Generate meal suggestion based on added meals."""
    if not meal_data:
        return "No food added yet! Start with a healthy meal."

    total_calories = sum(meal[1] for meal in meal_data)
    total_protein = sum(meal[2] for meal in meal_data)
    total_fat = sum(meal[3] for meal in meal_data)
    total_carbs = sum(meal[4] for meal in meal_data)

    if total_calories < 500:
        return "Try adding a healthy smoothie or a protein-rich snack!"
    elif total_protein < 30:
        return "Increase your protein intake with eggs, chicken, or tofu!"
    elif total_fat > 40:
        return "Reduce fatty foods and add more fiber-rich vegetables!"
    elif total_carbs > 100:
        return "Balance your carbs with lean proteins!"
    else:
        return "Your meal is well-balanced! Keep going!"

@app.route('/get_meal_suggestion', methods=['POST'])
def get_meal_suggestion():
    data = request.get_json()
    user_email = data.get('email')
    date = data.get('date')

    if not user_email:
        return jsonify({'error': 'Email not provided'}), 400

    meal_data = get_meal_data(user_email, date)
    suggestion = generate_meal_suggestion(meal_data)

    return jsonify({'suggested_meals': meal_data, 'suggestion': suggestion})

@app.route('/logout')
def logout():
    """Logs the user out by clearing the session."""
    session.clear()  # Or session.pop('email', None) if you only want to remove the email
    return redirect(url_for('login'))  # Redirect to the login page

if __name__ == '__main__':
    app.run(debug=True)
