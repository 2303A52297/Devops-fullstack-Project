from flask import Flask, render_template, request, redirect, session, g
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import math

app = Flask(__name__)
app.secret_key = "secret123"

# ---------- DB CONNECTION (FIXED) ----------
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect("database.db", timeout=20)
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()

# ---------- INIT DB ----------
def init_db():
    conn = sqlite3.connect('database.db')
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS houses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        price INTEGER,
        owner TEXT,
        phone TEXT,
        address TEXT,
        latitude REAL,
        longitude REAL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS interests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        house_id INTEGER
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ---------- DISTANCE ----------
def distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

# ---------- SIGNUP ----------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        conn = get_db()
        cur = conn.cursor()

        cur.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                    (request.form["username"],
                     generate_password_hash(request.form["password"]),
                     request.form["role"]))

        conn.commit()
        return redirect("/login")

    return render_template("signup.html")

# ---------- LOGIN ----------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        conn = get_db()
        cur = conn.cursor()

        cur.execute("SELECT password, role FROM users WHERE username=?",
                    (request.form['username'],))
        user = cur.fetchone()

        if user and check_password_hash(user[0], request.form['password']):
            session["user"] = request.form['username']
            session["role"] = user[1]

            return redirect('/owner_dashboard' if user[1]=="owner" else '/user_dashboard')

        return render_template('login.html', error="Invalid credentials")

    return render_template('login.html')

# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ---------- USER LOCATION ----------
@app.route('/get-location')
def get_location():
    if "user" not in session:
        return redirect("/login")
    return render_template('get_location.html')

# ---------- HOME ----------
@app.route("/")
def home():
    return render_template("index.html")

# ---------- HOUSES ----------
@app.route("/houses")
def houses():
    if "user" not in session:
        return redirect("/login")

    lat = float(request.args.get("lat"))
    lon = float(request.args.get("lon"))

    bhk = request.args.get("bhk")
    max_price = request.args.get("price")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM houses")
    data = cur.fetchall()

    result = []

    for h in data:

        # ✅ BHK filter
        if bhk and bhk != h[1]:
            continue

        # ✅ Price filter
        if max_price and max_price.strip():
            if h[2] > int(max_price):
                continue

        # ✅ Distance filter
        d = distance(lat, lon, h[6], h[7])
        if d <= 20:
            result.append((h, d))

    result.sort(key=lambda x: x[1])

    return render_template("houses.html", houses=result, user_lat=lat, user_lon=lon)

# ---------- ADD HOUSE ----------
@app.route("/add_house", methods=["GET","POST"])
def add_house():
    if "user" not in session:
        return redirect("/login")

    if request.method == "POST":
        conn = get_db()
        cur = conn.cursor()

        cur.execute(
            "INSERT INTO houses(type,price,owner,phone,address,latitude,longitude) VALUES(?,?,?,?,?,?,?)",
            (request.form["type"], request.form["price"], request.form["owner"],
             request.form["phone"], request.form["address"],
             request.form["latitude"], request.form["longitude"])
        )

        conn.commit()
        return redirect("/owner_dashboard")

    return render_template("add_house.html")

# ---------- OWNER DASHBOARD ----------
@app.route("/owner_dashboard")
def owner_dashboard():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    SELECT houses.*, GROUP_CONCAT(interests.username)
    FROM houses
    LEFT JOIN interests ON houses.id = interests.house_id
    GROUP BY houses.id
    """)

    return render_template("dashboard.html", houses=cur.fetchall())

# ---------- USER DASHBOARD ----------
@app.route("/user_dashboard")
def user_dashboard():
    return redirect("/get-location")


#interest
@app.route("/interest/<int:house_id>", methods=["POST"])
def interest(house_id):
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    cur = conn.cursor()

    cur.execute("INSERT INTO interests(username, house_id) VALUES(?,?)",
                (session["user"], house_id))

    conn.commit()
    return redirect(request.referrer)

# ---------- DELETE ----------
@app.route("/delete/<int:id>")
def delete(id):
    conn = get_db()
    cur = conn.cursor()

    cur.execute("DELETE FROM houses WHERE id=?", (id,))
    conn.commit()

    return redirect("/owner_dashboard")

# ---------- SAMPLE DATA (FIXED LOCK ISSUE) ----------
@app.route("/add_sample")
def add_sample():
    conn = get_db()
    cur = conn.cursor()

    sample_data = [
        ("1BHK",7000,"Mahesh","9876509876","Subedari",17.9751,79.5902),
        ("2BHK",12000,"Suresh","9876512345","Kazipet",17.9784,79.6062),
        ("1BHK",8000,"Ramesh","9876543210","Hanamkonda",17.9689,79.5941),
        ("3BHK",20000,"Lakshmi","9876598765","Warangal City",17.9680,79.5930),
        ("2BHK",15000,"Anil","9876501122","Hunter Road",17.9715,79.6020),
        ("1BHK",6000,"Kiran","9876502233","Naimnagar",17.9725,79.5955),
        ("3BHK",22000,"Ravi","9876503344","KUC Road",17.9830,79.5300),
        ("2BHK",13000,"Prasad","9876504455","Balasamudram",17.9758,79.6012),
        ("1BHK",7500,"Venu","9876505566","Excise Colony",17.9699,79.5999),
        ("2BHK",14000,"Srinu","9876506677","Kakatiya Colony",17.9705,79.5970)
    ]

    for h in sample_data:
        cur.execute(
            "INSERT INTO houses(type,price,owner,phone,address,latitude,longitude) VALUES(?,?,?,?,?,?,?)",
            h
        )

    conn.commit()
    return "✅ Sample houses added!"
if __name__ == "__main__":
    app.run(debug=True)