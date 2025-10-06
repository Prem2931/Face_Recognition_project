from random import randint
from flask import Flask, render_template, request, Response, redirect, send_file,session,url_for
from flask_login import LoginManager,login_required,UserMixin, current_user,login_user,logout_user
from flask_mail import Mail,Message
from flask_sqlalchemy import SQLAlchemy
from scipy.spatial import distance as dist
import dlib
from imutils import face_utils
import os
import cv2
import numpy as np
import csv
import face_recognition
from deepface import DeepFace
from datetime import datetime
import timeit
import time
from playsound import playsound
import pandas as pd
import plotly
import plotly.express as px
import json

app = Flask(__name__)

#configurations for database and mail
app.config['SQLALCHEMY_DATABASE_URI'] = "sqlite:///EmployeeDB.db"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'mysecretkey'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return users.query.get(user_id)

#employee database 
class employee(db.Model):
    id = db.Column(db.String(20), primary_key=True)
    name = db.Column(db.String(20), nullable=False)
    department = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(20), nullable=False)
    hiringDate = db.Column(db.String(10), default=datetime.now().strftime("%d-%m-%Y"))

    def __repr__(self) -> str:
        return f"{self.id} - {self.name} - {self.department} - {self.email} - {self.hiringDate}"

#users/owner database
class users(db.Model,UserMixin):
    id = db.Column(db.String(20), primary_key=True)
    username = db.Column(db.String(20), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable = True) 
    mail = db.Column(db.String(80), nullable = True) 
    password = db.Column(db.String(80), nullable=False)
    dateCreated = db.Column(db.DateTime, default = datetime.utcnow)

    def __repr__(self):
        return '<User {}>'.format(self.username)

path = 'static/TrainingImages'
predictor = dlib.shape_predictor("shape_predictor_68_face_landmarks.dat")

@app.route('/')
def index():
    try:
        cap.release()
    except:
        pass
    try:
        cap2.release()
    except:
        pass
    return render_template('index.html')

#user login
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = users.query.filter_by(username=username).first()
        #if user exist in database then login otherwise back to login page a message
        if user is not None and user.password == password:
            login_user(user)
            return redirect('/')
        else:
            return render_template('login.html', incorrect=True)
    return render_template('login.html')

#user logout
@app.route('/logout', methods=['GET', 'POST'])
@login_required
def logout():
    logout_user()
    return redirect('/')

#to mail employee/user for successful registraition 
def send_mail(email, text):
    msg = Message('Successfully Registered', recipients=[email], sender = 'employeesecurity@facerecog.com', body=text)
    mail_.send(msg)

#user registration
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        id = request.form['id']
        username = request.form['username']
        name = request.form['name']
        mail = request.form['mail']
        pass1 = request.form['pass']
        pass2 = request.form['pass2']

        #check if the owner id and username are unique or not.
        user = users.query.filter_by(username=username).first()
        user2 = users.query.filter_by(id = id).first()
        #if not unique or passwords do not match then back to sign up page with informative message, otherwise register the user
        if user is not None or user2 is not None:
            return render_template('signup.html', incorrect=True, msg = 'User with same ID or Username already exist')
        elif pass1 != pass2:
            return render_template('signup.html', incorrect = True, msg = "Passwords do not match")
        else:
            new_user = users(id = id,name = name, mail = mail,username=username, password=pass1)
            db.session.add(new_user)
            db.session.commit()
#             msg = f'''Hello {new_user.name}
# Your owner account has been successfully created

# Thank You.
# Face Recognition Based Employee Attendance Logger
# '''
#             send_mail(new_user.mail,msg)
            return render_template('login.html', registered = True)

    return render_template('signup.html')




#add new employee in the employee database
@app.route("/add", methods=['GET', 'POST'])
@login_required
def add():
    try:
        cap2.release()
    except:
        pass
    invalid =0
    if request.method == 'POST':
        id = request.form['id']
        name = request.form['name']
        dept = request.form['dept']
        mail = request.form['mail']
        #in below code invalid = 0 for no problem, invalid = 1 for not a unique id, invalid=2 for not uploading photo
        #if account created the send mail to the employee otherwise rollback last submission
        try:
            invalid = 1
            emp = employee(id=id, name=name, department=dept, email=mail)
            db.session.add(emp)
            db.session.commit()
            fileNm = id + '.jpg'
           # msg = f'''Hi {name},Welcome to the organization.you have been successfully registered in employee database.Thank You.Face Recognition Based Employee Attendance Logger'''
            # send_mail(mail,msg)
            try:
                photo = request.files['photo']
                photo.save(os.path.join(path, fileNm))
            except:
                invalid = 2
                cv2.imwrite(os.path.join(path, fileNm), pic)
                del globals()['pic']
            invalid = 0
        except:
            db.session.rollback()
    allRows = employee.query.all()
    return render_template("insertPage.html", allRows=allRows, invalid = invalid)




#to delete an existing employee
@app.route("/delete/<string:id>")
@login_required
def delete(id):
    #delete from database
    emp = employee.query.filter_by(id=id).first()
    db.session.delete(emp)
    db.session.commit()
    fn = id + ".jpg"
    #delete photo stored in training images
    try:
        os.unlink(os.path.join(path, fn))
    except:
        pass
    #marking status as terminated in attendance records for deleted employee
    df = pd.read_csv("static/records.csv")
    df.loc[df["Id"] == id, "Status"] = "Terminated"
    df.to_csv("static/records.csv", index=False)

    return redirect("/add")

#to update an existing employee
@app.route("/update", methods=['GET', 'POST'])
@login_required
def update():
    id = request.form['id']
    emp = employee.query.filter_by(id=id).first()
    #upate in database
    emp.name = request.form['name']
    emp.department = request.form['dept']
    emp.email = request.form['mail']
    db.session.commit()
    #update photo
    fileNm = id + '.jpg'
    try:
        try:
            photo = request.files['photo']
            photo.save(os.path.join(path, fileNm))
        except:
            cv2.imwrite(os.path.join(path, fileNm), pic)
            del globals()['pic']
    except:
        pass
    #update in attendance records
    df = pd.read_csv("static/records.csv")
    df.loc[(df["Id"] == id) & (df['Status'] == 'On Service'), ['Name','Department']] = [emp.name,emp.department]
    df.to_csv("static/records.csv", index=False)
    return redirect("/add")

#generating frames for capturing photo ny detecting smile 
def gen_frames_takePhoto():
    start = timeit.default_timer()
    captured = False
    countdown_started = False
    countdown_val = 10  # start countdown from 10
    countdown_start_time = None

    while True:
        ret, frame = cap2.read()  # read the camera feed
        if not ret:
            break

        # Resize + RGB convert for detection
        frameS = cv2.resize(frame, (0, 0), None, 0.25, 0.25)
        frameS = cv2.cvtColor(frameS, cv2.COLOR_BGR2RGB)
        facesLoc = face_recognition.face_locations(frameS)

        if len(facesLoc) > 1:
            cv2.putText(frame, "Only one person allowed", (100, 150),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

        elif len(facesLoc) == 1 and not captured:
            if not countdown_started:
                countdown_started = True
                countdown_start_time = timeit.default_timer()

            if countdown_started and not captured:
                passed = int(timeit.default_timer() - countdown_start_time)
                remaining = countdown_val - passed

                if remaining >= 0:
                    # show countdown number big in center
                    cv2.putText(frame, str(remaining),
                                (frame.shape[1]//2 - 50, frame.shape[0]//2),
                                cv2.FONT_HERSHEY_SIMPLEX, 5, (0, 255, 0), 10)
                else:
                    # countdown finished → capture once
                    global pic
                    pic = frame.copy()
                    playsound("static/cameraSound.wav")
                    captured = True
                    cap2.release()

                    # return last frame after capture
                    ret, buffer = cv2.imencode('.jpg', frame)
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                    break

        # Always stream current frame
        ret, buffer = cv2.imencode('.jpg', frame)
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')




@app.route('/takePhoto', methods=['GET', 'POST'])
def takePhoto():
    global cap2
    cap2 = cv2.VideoCapture(0 + cv2.CAP_DSHOW)  # start camera
    return Response(gen_frames_takePhoto(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')



#encodings of known faces
@app.route("/encode")
@login_required
def encode():
    images = []
    myList = os.listdir(path)

    global encodedList
    global imgNames

    #function for saving images name ie employees' ids in imgNames
    def findClassNames(myList):
        cNames = []
        for l in myList:
            curImg = cv2.imread(f'{path}/{l}')
            images.append(curImg)
            cNames.append(os.path.splitext(l)[0])
        return cNames
    #function for saving face encodings in encodedList
    def findEncodings(images):
        encodeList = []
        for img in images:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            try:
                encode = face_recognition.face_encodings(img)[0]
                encodeList.append(encode)
            except:
                pass
        return encodeList

    imgNames = findClassNames(myList)
    encodedList = findEncodings(images)
    return render_template("recogPage.html")

#generating frames for recognizer
def gen_frames(): 
    oldIds = []  # temporary IDs for this session

    # function to mark attendance
    def markEntry(id):
        with open('static/records.csv', 'a+') as f:  # append mode for multiple entries
            now = datetime.now()
            date = now.strftime("%d-%m-%Y")
            dtime = now.strftime('%H:%M:%S')
            emp = employee.query.filter_by(id=id).first()
            f.writelines(f'\n{id},{emp.name},{emp.department},{dtime},{date},{"On Service"}')

    # ----- Liveness check functions -----
    def eye_aspect_ratio(eye_points):
        A = np.linalg.norm(eye_points[1] - eye_points[5])
        B = np.linalg.norm(eye_points[2] - eye_points[4])
        C = np.linalg.norm(eye_points[0] - eye_points[3])
        return (A + B) / (2.0 * C)

    def is_blinking(landmarks):
        leftEye = np.array([(landmarks.part(36).x, landmarks.part(36).y),
                            (landmarks.part(37).x, landmarks.part(37).y),
                            (landmarks.part(38).x, landmarks.part(38).y),
                            (landmarks.part(39).x, landmarks.part(39).y),
                            (landmarks.part(40).x, landmarks.part(40).y),
                            (landmarks.part(41).x, landmarks.part(41).y)], np.float32)
        rightEye = np.array([(landmarks.part(42).x, landmarks.part(42).y),
                             (landmarks.part(43).x, landmarks.part(43).y),
                             (landmarks.part(44).x, landmarks.part(44).y),
                             (landmarks.part(45).x, landmarks.part(45).y),
                             (landmarks.part(46).x, landmarks.part(46).y),
                             (landmarks.part(47).x, landmarks.part(47).y)], np.float32)
        ear = (eye_aspect_ratio(leftEye) + eye_aspect_ratio(rightEye)) / 2.0
        return ear < 0.23  # relaxed threshold for blink

    def is_head_moved(landmarks, img_shape):
        model_points = np.array([
            (0.0, 0.0, 0.0),        
            (0.0, -330.0, -65.0),   
            (-225.0, 170.0, -135.0),
            (225.0, 170.0, -135.0), 
            (-150.0, -150.0, -125.0), 
            (150.0, -150.0, -125.0)  
        ])
        image_points = np.array([
            (landmarks.part(30).x, landmarks.part(30).y),
            (landmarks.part(8).x, landmarks.part(8).y),
            (landmarks.part(36).x, landmarks.part(36).y),
            (landmarks.part(45).x, landmarks.part(45).y),
            (landmarks.part(48).x, landmarks.part(48).y),
            (landmarks.part(54).x, landmarks.part(54).y)
        ], dtype="double")

        h, w = img_shape[:2]
        focal_length = w
        center = (w/2, h/2)
        camera_matrix = np.array(
            [[focal_length, 0, center[0]],
             [0, focal_length, center[1]],
             [0, 0, 1]], dtype="double"
        )
        dist_coeffs = np.zeros((4, 1))
        success, rotation_vector, _ = cv2.solvePnP(model_points, image_points, camera_matrix, dist_coeffs, flags=cv2.SOLVEPNP_ITERATIVE)
        if not success:
            return False
        rmat, _ = cv2.Rodrigues(rotation_vector)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)
        yaw = angles[1] * 180
        pitch = angles[0] * 180
        return abs(yaw) > 20 or abs(pitch) > 15  # relaxed head movement threshold

    # ----- Main loop -----
    while True:
        success, img = cap.read()
        if success is True:
            img = cv2.flip(img,1)
            imgS = cv2.resize(img, (0, 0), None, 0.25, 0.25)
            imgS = cv2.cvtColor(imgS, cv2.COLOR_BGR2RGB)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            cv2.putText(img, datetime.now().strftime("%D %H:%M:%S"),
                        (10, 15), cv2.FONT_HERSHEY_COMPLEX_SMALL, 1, (0, 0, 255), 1)

            facesCurFrame = face_recognition.face_locations(imgS)
            encodesCurFrame = face_recognition.face_encodings(imgS, facesCurFrame)

            # ---- Restrict to only one face ----
            if len(facesCurFrame) > 1:
                cv2.putText(img, "Only one person allowed in frame",
                            (50, 50), cv2.FONT_HERSHEY_TRIPLEX, 0.8, (0, 0, 255), 2)
            else:
                for encodeFace, faceLoc in zip(encodesCurFrame, facesCurFrame):
                    matches = face_recognition.compare_faces(encodedList, encodeFace)
                    faceDis = face_recognition.face_distance(encodedList, encodeFace)
                    matchIndex = np.argmin(faceDis)

                    y1, x2, y2, x1 = [v * 4 for v in faceLoc]

                    # ---- Stricter threshold (0.4 instead of 0.5) ----
                    if matches[matchIndex] and faceDis[matchIndex] < 0.4:
                        Id = imgNames[matchIndex]
                        emp = employee.query.filter_by(id=Id).first()

                        rect = dlib.rectangle(x1, y1, x2, y2)
                        landmarks = predictor(gray, rect)

                        blinked = is_blinking(landmarks)
                        moved = is_head_moved(landmarks, img.shape)

                        if blinked and moved and Id not in oldIds:  # mark once per session
                            markEntry(Id)
                            oldIds.append(Id)
                            cv2.putText(img, "Attendance Marked", (x1, y2 + 75),
                                        cv2.FONT_HERSHEY_TRIPLEX, 0.7, (0,255,0), 2)
                        elif blinked and moved:
                            cv2.putText(img, "Already Marked", (x1, y2 + 75),
                                        cv2.FONT_HERSHEY_TRIPLEX, 0.7, (0,255,0), 2)
                        else:
                            cv2.putText(img, "Blink & Move Head", (x1, y2 + 75),
                                        cv2.FONT_HERSHEY_TRIPLEX, 0.7, (0,255,255), 2)

                        cv2.putText(img, Id, (x1, y2 + 25),
                                    cv2.FONT_HERSHEY_TRIPLEX, 0.8, (0, 255, 0), 2)
                        cv2.putText(img, emp.name, (x1, y2 + 50),
                                    cv2.FONT_HERSHEY_TRIPLEX, 0.8, (0, 255, 0), 2)
                        cv2.rectangle(img, (x1, y1), (x2, y2-4), (0,255,0), 2)

                    else:
                        cv2.putText(img, 'Unknown', (x1, y2 + 25),
                                    cv2.FONT_HERSHEY_TRIPLEX, 0.8, (0, 0, 255), 2)
                        cv2.rectangle(img, (x1, y1), (x2, y2), (0,0,255), 2)

            ret, buffer = cv2.imencode('.jpg', img)
            img = buffer.tobytes()
            yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n'+img+b'\r\n')


            
#passing generated frames to html page 'recogPage.html'
@app.route('/video', methods=['GET', 'POST'])
def video():
    global cap
    cap = cv2.VideoCapture(0)
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')
#show attendance records
@app.route("/AttendanceSheet")
@login_required
def AttendanceSheet():
    rows = []
    with open('static/records.csv') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(dict(row))
    fieldnames = ['Id', 'Name', 'Department', 'Time', 'Date', 'Status']
    return render_template('RecordsPage.html', allrows=rows, fieldnames=fieldnames, len=len)

# download all records (combined for all dates)
@app.route("/downloadAll")
def downloadAll():
    return send_file('static/records.csv', as_attachment=True)

# download today's attendance records only
@app.route("/downloadToday")
def downloadToday():
    #extracting todays' records only
    df = pd.read_csv("static/records.csv")
    df = df[df['Date'] == datetime.now().strftime("%d-%m-%Y")]
    df.to_csv("static/todayAttendance.csv", index=False)
    return send_file('static/todayAttendance.csv', as_attachment=True)

# reset today's attendance
@app.route("/resetToday")
@login_required
def resetToday():
    df = pd.read_csv("static/records.csv")
    df = df[df['Date'] != datetime.now().strftime("%d-%m-%Y")]
    df.to_csv("static/records.csv", index=False)
    return redirect('/AttendanceSheet')



if __name__ == "__main__":
    db.create_all()
    app.run(debug=True, port=7000)
