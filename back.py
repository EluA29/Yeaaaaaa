!pip install flask-cors
!pip install apscheduler
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import cv2, os, json, smtplib
from datetime import datetime
from email.mime.text import MIMEText
from apscheduler.schedulers.background import BackgroundScheduler

# ------------------ CONFIG ------------------
UPLOAD_FOLDER = "uploads"
DATA_FOLDER = "data"
PASS_SCORE = 75

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "eliabawaju9493@gmail.com"        # CHANGE THIS
SENDER_PASSWORD = "12345678"        # CHANGE THIS
GOJO_CAPTAINS_EMAIL = "gojo.captains@email.com"

SCHEDULE_FILE = f"{DATA_FOLDER}/schedule.json"
RECORDS_FILE = f"{DATA_FOLDER}/records.json"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DATA_FOLDER, exist_ok=True)

# ------------------ APP ------------------
app = Flask(__name__, static_folder="static", template_folder="templates")
CORS(app)

# ------------------ HELPER FUNCTIONS ------------------
def load_json(path, default):
    if os.path.exists(path):
        with open(path,"r") as f:
            return json.load(f)
    return default

def save_json(path, data):
    with open(path,"w") as f:
        json.dump(data,f,indent=4)

# ------------------ DATA ------------------
# Example schedule (change emails to your students)
schedule = load_json(SCHEDULE_FILE, {
    "Monday":{"Breakfast":"s1@email.com","Lunch":"s2@email.com","Dinner":"s3@email.com"},
    "Tuesday":{"Breakfast":"s4@email.com","Lunch":"s5@email.com","Dinner":"s6@email.com"},
    "Wednesday":{"Breakfast":"s7@email.com","Lunch":"s8@email.com","Dinner":"s9@email.com"},
    "Thursday":{"Breakfast":"s10@email.com","Lunch":"s11@email.com","Dinner":"s12@email.com"},
    "Friday":{"Breakfast":"s13@email.com","Lunch":"s14@email.com","Dinner":"s15@email.com"},
    "Saturday":{"Breakfast":"s16@email.com","Lunch":"s17@email.com","Dinner":"s18@email.com"},
    "Sunday":{"Breakfast":"s19@email.com","Lunch":"s20@email.com","Dinner":"s21@email.com"}
})

records = load_json(RECORDS_FILE, [])

# ------------------ EMAIL ------------------
def send_email(to_email, subject, message):
    try:
        msg = MIMEText(message)
        msg["From"]=SENDER_EMAIL
        msg["To"]=to_email
        msg["Subject"]=subject
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SENDER_EMAIL,SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()
        print(f"Email sent to {to_email}")
    except Exception as e:
        print(f"Failed to send email to {to_email}: {e}")

# ------------------ CLEANLINESS CHECK ------------------
def analyze_table(image_path):
    img = cv2.imread(image_path)
    if img is None: return 0,"INVALID"
    img = cv2.resize(img,(800,600))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray,30,100)
    score = max(0,100 - cv2.countNonZero(edges)/100)
    status = "CLEAN" if score>=PASS_SCORE else "UNCLEAN"
    return round(score,1),status

# ------------------ ROUTES ------------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/schedule",methods=["GET"])
def get_schedule():
    return jsonify(schedule)

@app.route("/records",methods=["GET"])
def get_records():
    return jsonify(records)

@app.route("/upload",methods=["POST"])
def upload():
    email = request.form.get("email")
    day = request.form.get("day")
    meal = request.form.get("meal")
    photo = request.files.get("photo")
    if not all([email,day,meal,photo]):
        return jsonify({"error":"Missing data"}),400

    filename=f"{email}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
    path=os.path.join(UPLOAD_FOLDER,filename)
    photo.save(path)

    score,status=analyze_table(path)
    record={"email":email,"day":day,"meal":meal,"time":datetime.now().isoformat(),"score":score,"status":status}

    records.append(record)
    save_json(RECORDS_FILE,records)

    if status=="UNCLEAN":
        send_email(GOJO_CAPTAINS_EMAIL,"UNCLEAN TABLE ALERT",
                   f"{email} did not clean table on {day} ({meal}). Score: {score}%")

    return jsonify(record)

# ------------------ DAILY CHECK ------------------
def daily_check():
    today=datetime.now().strftime("%A")
    today_records=[r for r in records if r["day"]==today]
    for meal,email in schedule.get(today,{}).items():
        cleaned=any(r["email"]==email and r["meal"]==meal for r in today_records)
        if not cleaned:
            send_email(email,"REMINDER: TABLE CLEANING",
                       f"You were assigned to clean table today ({today} - {meal}) but no photo submitted.")

scheduler=BackgroundScheduler()
scheduler.add_job(daily_check,"cron",hour=20)  # runs every day at 8 PM
scheduler.start()

# ------------------ RUN ------------------
if __name__=="__main__":
    app.run(host="0.0.0.0",port=5000)
