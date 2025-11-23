from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
import pickle
import io
import torch
from torchvision import transforms
from PIL import Image
from markupsafe import Markup
from werkzeug.security import generate_password_hash, check_password_hash
from utils.disease import disease_dic
from utils.model import ResNet9
import requests
from utils.harvest_advice import harvest_advice_data

import os
import utils.transport
import utils.session
app = Flask(__name__)
app.secret_key = os.urandom(24)  
weather_api_key = "9d7cde1f6d07ec55650544be1631307e"

disease_classes = [
    'Apple___Apple_scab', 'Apple___Black_rot', 'Apple___Cedar_apple_rust', 'Apple___healthy',
    'Blueberry___healthy', 'Cherry_(including_sour)___Powdery_mildew', 'Cherry_(including_sour)___healthy',
    'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot', 'Corn_(maize)___Common_rust_',
    'Corn_(maize)___Northern_Leaf_Blight', 'Corn_(maize)___healthy', 'Grape___Black_rot',
    'Grape___Esca_(Black_Measles)', 'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)', 'Grape___healthy',
    'Orange___Haunglongbing_(Citrus_greening)', 'Peach___Bacterial_spot', 'Peach___healthy',
    'Pepper,_bell___Bacterial_spot', 'Pepper,_bell___healthy', 'Potato___Early_blight', 'Potato___Late_blight',
    'Potato___healthy', 'Raspberry___healthy', 'Soybean___healthy', 'Squash___Powdery_mildew',
    'Strawberry___Leaf_scorch', 'Strawberry___healthy', 'Tomato___Bacterial_spot', 'Tomato___Early_blight',
    'Tomato___Late_blight', 'Tomato___Leaf_Mold', 'Tomato___Septoria_leaf_spot',
    'Tomato___Spider_mites Two-spotted_spider_mite', 'Tomato___Target_Spot',
    'Tomato___Tomato_Yellow_Leaf_Curl_Virus', 'Tomato___Tomato_mosaic_virus', 'Tomato___healthy'
]

disease_model_path = 'models/plant_disease_model.pth'
disease_model = ResNet9(3, len(disease_classes))
disease_model.load_state_dict(torch.load(disease_model_path, map_location=torch.device('cpu')))
disease_model.eval()

with open('models/label_encoder.pkl', 'rb') as file:
    label_encoder = pickle.load(file)

@app.route('/')
def home():
    return render_template('index.html', title='Harvestify - Home')



@app.route('/weather', methods=['GET', 'POST'])
def weather():
    weather_data = None
    if request.method == 'POST':
        city = request.form['city']
        api_key = '8a613daedbe990e9f484257accc0c09c' 
        url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"

        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            weather_data = {
                'city': city.title(),
                'temp': data['main']['temp'],
                'description': data['weather'][0]['description'].title(),
                'humidity': data['main']['humidity']
            }
        else:
            flash("City not found or API error", "danger")

    return render_template('weather.html', weather_data=weather_data)

api_key = '8a613daedbe990e9f484257accc0c09c' 

@app.route('/harvest-recommend', methods=['GET', 'POST'])
def harvest_recommend():
    recommendation = None
    if request.method == 'POST':
        city = request.form['city']
        file = request.files.get('file')

        if not file or not city:
            flash("Both image and city name are required!", "danger")
            return render_template('harvest_recommend.html')
        url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
        response = requests.get(url)
        if response.status_code != 200:
            flash("City not found or API error", "danger")
            return render_template('harvest_recommend.html')

        data = response.json()
        temp = data['main']['temp']
        humidity = data['main']['humidity']
        img = file.read()
        plant_disease, confidence = predict_image(img)
        key = plant_disease.strip()
        
        print("Predicted Disease:", key)
        print("Available Diseases:", harvest_advice_data.keys())

        if key in harvest_advice_data:
            rule = harvest_advice_data[key]
            if isinstance(rule, dict):
                if 'min_temp' in rule:
                    if rule['min_temp'] <= temp <= rule.get('max_temp', 100) and humidity <= rule.get('max_humidity', 100):
                        recommendation = rule['advice']
                    else:
                        recommendation = "Weather not ideal for harvesting now. Try again later."
                else:
                    recommendation = rule['advice']
            else:
                recommendation = str(rule)  
        else:
            recommendation = "No harvest info found for this condition."

        return render_template('harvest_result.html',
                               recommendation=recommendation,
                               plant_disease=plant_disease,
                               confidence=confidence,
                               city=city.title(),
                               temp=temp,
                               humidity=humidity)

    return render_template('harvest_recommend.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_pw = generate_password_hash(password)

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_pw))
            conn.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Username already exists.", "danger")
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, password FROM users WHERE username=?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            session['username'] = username
            flash("Login successful!", "success")
            return redirect(url_for('buy_sell'))
        else:
            flash("Invalid credentials", "danger")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for('login'))

@app.route('/buy_sell', methods=['GET', 'POST'])
def buy_sell():
    if 'user_id' not in session:
        flash("You need to login first.", "warning")
        return redirect(url_for('login'))

    if request.method == 'POST':
        farmer_name = request.form.get('farmer_name')
        crop_name = request.form.get('crop_name')
        price = request.form.get('price')
        quantity = request.form.get('quantity')

        if farmer_name and crop_name and price and quantity:
            conn = sqlite3.connect('database.db')
            cursor = conn.cursor()
            cursor.execute("INSERT INTO crops (farmer_name, crop_name, price, quantity) VALUES (?, ?, ?, ?)",
                           (farmer_name, crop_name, price, quantity))
            conn.commit()
            conn.close()

            flash("Crop listed successfully!", "success")
            return redirect(url_for('available_crops'))
    return render_template('buy_sell.html')

@app.route('/available_crops')
def available_crops():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM crops")
    crops = cursor.fetchall()
    conn.close()
    return render_template('available_crops.html', crops=crops)

@app.route('/delete_crop/<int:crop_id>', methods=['POST'])
def delete_crop(crop_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM crops WHERE id=?", (crop_id,))
    conn.commit()
    conn.close()
    flash("Crop deleted successfully!", "success")
    return redirect(url_for('available_crops'))

@app.route('/edit_crop/<int:crop_id>', methods=['GET', 'POST'])
def edit_crop(crop_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM crops WHERE id=?", (crop_id,))
    crop = cursor.fetchone()

    if request.method == 'POST':
        farmer_name = request.form.get('farmer_name')
        crop_name = request.form.get('crop_name')
        price = request.form.get('price')
        quantity = request.form.get('quantity')
        cursor.execute("UPDATE crops SET farmer_name=?, crop_name=?, price=?, quantity=? WHERE id=?",
                       (farmer_name, crop_name, price, quantity, crop_id))
        conn.commit()
        conn.close()

        flash("Crop updated successfully!", "success")
        return redirect(url_for('available_crops'))

    conn.close()
    return render_template('edit_crop.html', crop=crop)

@app.route('/disease-predict', methods=['GET', 'POST'])
def disease_prediction():
    if request.method == 'GET':
        return render_template('disease.html', title='Harvestify - Disease Detection')

    if 'file' not in request.files:
        flash("No file selected", "danger")
        return redirect(request.url)

    file = request.files.get('file')
    if not file:
        return render_template('disease.html', title='Harvestify - Disease Detection')

    try:
        img = file.read()
        predicted_class, confidence = predict_image(img)
        prediction = Markup(str(disease_dic[predicted_class]))
        return render_template('disease-result.html', prediction=prediction, confidence=confidence,
                               predicted_class=predicted_class, title='Harvestify - Disease Detection')
    except Exception as e:
        flash(f"Error: {str(e)}", "danger")
        return render_template('disease.html', title='Harvestify - Disease Detection')

def predict_image(img):
    transform = transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.ToTensor()
    ])
    image = Image.open(io.BytesIO(img)).convert('RGB')
    img_t = transform(image).unsqueeze(0)

    with torch.no_grad():
        outputs = disease_model(img_t)
        probs = torch.nn.functional.softmax(outputs, dim=1)
        confidence = torch.max(probs).item() * 100
        predicted_class = torch.argmax(probs).item()

    return disease_classes[predicted_class], round(confidence, 2)

if __name__ == '__main__':
    app.run(debug=True)
