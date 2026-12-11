from flask import Flask, render_template, request, redirect, session
import sqlite3
import requests
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret"

API_KEY = "da0a3875f0b0c5681ce94b2e8e26a413"

# ---------- DATABASE ----------
def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        medical TEXT,
        contact TEXT
    )''')
    conn.commit()
    conn.close()

init_db()

# ---------- LOGIN ----------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = sqlite3.connect("users.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE email=?", (email,))
        user = c.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):
            session["user"] = user[0]
            return redirect("/dashboard")

        return "Invalid login"

    return render_template("login.html")


# ---------- SIGNUP ----------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        hashed = generate_password_hash(request.form["password"])

        data = (
            request.form["name"],
            request.form["email"],
            hashed,
            request.form["medical"],
            request.form["contact"]
        )

        conn = sqlite3.connect("users.db")
        c = conn.cursor()

        try:
            c.execute(
                "INSERT INTO users (name,email,password,medical,contact) VALUES (?,?,?,?,?)",
                data
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return "Email already exists"

        conn.close()

        return redirect("/")

    return render_template("signup.html")


# ---------- DASHBOARD ----------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")
    return render_template("dashboard.html")


# ---------- RESULT ----------
@app.route("/result", methods=["POST"])
def result():

    if "user" not in session:
        return redirect("/")

    city = request.form.get("city")
    lat = request.form.get("lat")
    lon = request.form.get("lon")

    # -----------------------------
    # 1. CURRENT LOCATION FIX
    # -----------------------------
    if lat and lon:
        try:
            lat = float(lat)
            lon = float(lon)
        except:
            return "❌ Invalid location data received"

    # -----------------------------
    # 2. CITY SEARCH FIX
    # -----------------------------
    elif city:
        city = city.strip()

        geo_url = f"https://api.openweathermap.org/geo/1.0/direct?q={city}&limit=1&appid={API_KEY}"
        geo_response = requests.get(geo_url).json()

        # STRICT VALIDATION
        if not isinstance(geo_response, list) or len(geo_response) == 0:
            return "❌ City not found. Please enter correct location."

        lat = geo_response[0].get("lat")
        lon = geo_response[0].get("lon")

        if lat is None or lon is None:
            return "❌ Unable to get coordinates for this city"

    else:
        return "❌ Please enter city or use current location"

    # -----------------------------
    # 3. AQI API (FIXED STRONG CHECK)
    # -----------------------------
    aqi_url = f"https://api.openweathermap.org/data/2.5/air_pollution?lat={lat}&lon={lon}&appid={API_KEY}"
    aqi_response = requests.get(aqi_url).json()

    # IMPORTANT FIX
    if not isinstance(aqi_response, dict):
        return "❌ AQI service error"

    if "list" not in aqi_response or not aqi_response["list"]:
        return "❌ AQI data not available for this location"

    try:
        aqi = aqi_response["list"][0]["main"]["aqi"]
    except:
        return "❌ AQI data format error"

    # -----------------------------
    # 4. STATUS
    # -----------------------------
    status_map = {
        1: ("Good", "green"),
        2: ("Moderate", "yellow"),
        3: ("Poor", "orange"),
        4: ("Unhealthy", "red"),
        5: ("Severe", "darkred")
    }

    status, color = status_map.get(aqi, ("Unknown", "gray"))

    # -----------------------------
    # 5. USER DATA
    # -----------------------------
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute("SELECT medical, contact FROM users WHERE id=?", (session["user"],))
    user = c.fetchone()
    conn.close()

    if not user:
        return "❌ User not found"

    medical, contact = user
    medical = medical or ""

    # -----------------------------
    # 6. ADVICE
    # -----------------------------
    if "asthma" in medical.lower() and aqi >= 2:
        advice = "⚠️ You have asthma. Avoid going outside."
    elif aqi >= 4:
        advice = "🚨 Air is unhealthy. Stay indoors."
    elif aqi == 3:
        advice = "😷 Wear a mask outside."
    else:
        advice = "✅ Air is safe"

    return render_template(
        "result.html",
        aqi=aqi,
        status=status,
        color=color,
        advice=advice,
        contact=contact
    )
# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ---------- RUN APP ----------
if __name__ == "__main__":
    app.run(debug=True)