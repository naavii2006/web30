from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, session
import sqlite3
import random
import smtplib
import time
from datetime import datetime, timedelta
import os

app = Flask(__name__)

app.secret_key = "secret123"

# Session timeout 10 min
app.permanent_session_lifetime = timedelta(minutes=10)


# =====================
# DATABASE INIT
# =====================

conn = sqlite3.connect('users.db')
cursor = conn.cursor()

cursor.execute("""

CREATE TABLE IF NOT EXISTS users(

id INTEGER PRIMARY KEY AUTOINCREMENT,

name TEXT,
username TEXT UNIQUE,
email TEXT UNIQUE,
phone TEXT,
dob TEXT,

about TEXT,

password TEXT,

profile_pic TEXT,

created_at TEXT,

failed_attempts INTEGER DEFAULT 0,

lock_time REAL DEFAULT 0

)

""")

conn.commit()
conn.close()


# =====================
# HOME
# =====================

@app.route('/')
def home():
    return render_template("index.html")


# =====================
# REGISTER + OTP
# =====================

@app.route('/register', methods=['GET','POST'])
def register():

    if request.method == 'POST':

        name=request.form['name'].strip()
        username=request.form['username'].strip()
        email=request.form['email'].strip()
        phone=request.form['phone'].strip()
        dob=request.form['dob']
        about=request.form['about'].strip()

        password=request.form['password']
        confirm=request.form['confirm_password']

        if password!=confirm:
            return "Passwords do not match"

        if len(password)<6:
            return "Password must be at least 6 characters"


        conn=sqlite3.connect('users.db')
        cursor=conn.cursor()

        cursor.execute("SELECT * FROM users WHERE username=?",(username,))
        if cursor.fetchone():
            conn.close()
            return "Username already exists"

        cursor.execute("SELECT * FROM users WHERE email=?",(email,))
        if cursor.fetchone():
            conn.close()
            return "Email already registered"

        conn.close()


        session['temp_user']={
        "name":name,
        "username":username,
        "email":email,
        "phone":phone,
        "dob":dob,
        "about":about,
        "password":generate_password_hash(password)
        }


        otp=str(random.randint(1000,9999))

        session['reg_otp']=otp
        session['otp_time']=time.time()


        server=smtplib.SMTP('smtp.gmail.com',587)
        server.starttls()

        server.login(
        "lightphoton3108@gmail.com",
        "havx mujo gxwy wxiz"
        )

        message=f"""Subject: Email Verification OTP

Your verification code is:

{otp}

Valid for 5 minutes.

Do NOT share this code.

Secure Account System
"""

        server.sendmail(
        "lightphoton3108@gmail.com",
        email,
        message
        )

        server.quit()

        return redirect('/verify_register')

    return render_template("register.html")


# =====================
# VERIFY REGISTER OTP
# =====================

@app.route('/verify_register',methods=['GET','POST'])
def verify_register():

    if 'reg_otp' not in session:
        return redirect('/register')

    if time.time()-session['otp_time']>300:
        session.clear()
        return "OTP Expired"

    if request.method=='POST':

        if request.form['otp']!=session['reg_otp']:
            return "Wrong OTP"

        user=session['temp_user']

        created=datetime.now().strftime("%b %Y")

        conn=sqlite3.connect('users.db')
        cursor=conn.cursor()

        cursor.execute("""
        INSERT INTO users
        (name,username,email,phone,dob,about,password,
        profile_pic,created_at,failed_attempts,lock_time)

        VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """,

        (user['name'],
        user['username'],
        user['email'],
        user['phone'],
        user['dob'],
        user['about'],
        user['password'],
        "default.png",
        created,
        0,
        0)
        )

        conn.commit()
        conn.close()

        session.clear()

        return redirect('/login')

    return render_template("verify_register.html")


# =====================
# LOGIN
# =====================

@app.route('/login',methods=['GET','POST'])
def login():

    if request.method=='POST':

        username=request.form['username']
        password=request.form['password']

        conn=sqlite3.connect('users.db')
        conn.row_factory=sqlite3.Row
        cursor=conn.cursor()

        cursor.execute(
        "SELECT * FROM users WHERE username=?",
        (username,)
        )

        user=cursor.fetchone()

        if not user:
            conn.close()
            return "Invalid username or password"


        # Lock 30 min

        if user['failed_attempts']>=3:

            if time.time()-user['lock_time']<1800:
                conn.close()
                return "Account locked for 30 minutes"

            else:
                cursor.execute(
                "UPDATE users SET failed_attempts=0 WHERE username=?",
                (username,)
                )
                conn.commit()


        if check_password_hash(user['password'],password):

            session.permanent=True
            session['username']=username

            cursor.execute(
            "UPDATE users SET failed_attempts=0 WHERE username=?",
            (username,)
            )

            conn.commit()
            conn.close()

            return redirect('/dashboard')


        else:

            attempts=user['failed_attempts']+1

            cursor.execute(
            "UPDATE users SET failed_attempts=? WHERE username=?",
            (attempts,username)
            )

            if attempts>=3:

                cursor.execute(
                "UPDATE users SET lock_time=? WHERE username=?",
                (time.time(),username)
                )

            conn.commit()
            conn.close()

            return f"Login Failed. Attempts left {3-attempts}"

    return render_template("login.html")


# =====================
# DASHBOARD
# =====================

@app.route('/dashboard')
def dashboard():

    if 'username' not in session:
        return redirect('/login')

    conn=sqlite3.connect('users.db')
    conn.row_factory=sqlite3.Row
    cursor=conn.cursor()

    cursor.execute(
    "SELECT * FROM users WHERE username=?",
    (session['username'],)
    )

    user=cursor.fetchone()

    conn.close()

    return render_template("dashboard.html",user=user)


# =====================
# EDIT PROFILE
# =====================

@app.route('/edit_profile',methods=['GET','POST'])
def edit_profile():

    if 'username' not in session:
        return redirect('/login')

    conn=sqlite3.connect('users.db')
    conn.row_factory=sqlite3.Row
    cursor=conn.cursor()


    if request.method=='POST':

        name=request.form['name']
        new_username=request.form['username']
        dob=request.form['dob']
        about=request.form['about']

        profile_pic=request.files['profile_pic']
        remove_pic=request.form.get('remove_pic')

        filename=None

        if remove_pic:
            filename="default.png"

        elif profile_pic.filename!="":

            upload_folder=os.path.join(app.root_path,"static","uploads")
            os.makedirs(upload_folder,exist_ok=True)

            filename=new_username+"_"+profile_pic.filename

            profile_pic.save(
            os.path.join(upload_folder,filename)
            )


        if filename:

            cursor.execute("""
            UPDATE users
            SET name=?,username=?,dob=?,about=?,profile_pic=?
            WHERE username=?
            """,
            (name,new_username,dob,about,
            filename,session['username'])
            )

        else:

            cursor.execute("""
            UPDATE users
            SET name=?,username=?,dob=?,about=?
            WHERE username=?
            """,
            (name,new_username,dob,about,
            session['username'])
            )


        conn.commit()
        conn.close()

        session['username']=new_username

        return redirect('/dashboard')


    cursor.execute(
    "SELECT * FROM users WHERE username=?",
    (session['username'],)
    )

    user=cursor.fetchone()

    conn.close()

    return render_template("edit_profile.html",user=user)


# =====================
# FORGOT PASSWORD OTP
# =====================

@app.route('/forgot',methods=['GET','POST'])
def forgot():

    if request.method=='POST':

        email=request.form['email']

        conn=sqlite3.connect('users.db')
        cursor=conn.cursor()

        cursor.execute(
        "SELECT * FROM users WHERE email=?",
        (email,)
        )

        user=cursor.fetchone()

        conn.close()

        if not user:
            return "Email not registered"


        otp=str(random.randint(1000,9999))

        session['otp']=otp
        session['reset_email']=email
        session['otp_time']=time.time()


        server=smtplib.SMTP('smtp.gmail.com',587)
        server.starttls()

        server.login(
        "lightphoton3108@gmail.com",
        "havx mujo gxwy wxiz"
        )

        message=f"""Subject: Password Reset OTP

Your OTP:

{otp}

Valid for 5 minutes.

Do NOT share this code.

Secure Account System
"""

        server.sendmail(
        "lightphoton3108@gmail.com",
        email,
        message
        )

        server.quit()

        return redirect('/verify')

    return render_template("forgot.html")


# =====================
# VERIFY RESET OTP
# =====================

@app.route('/verify',methods=['GET','POST'])
def verify():

    if 'otp' not in session:
        return redirect('/forgot')

    if time.time()-session['otp_time']>300:
        session.clear()
        return "OTP Expired"

    if request.method=='POST':

        if request.form['otp']==session['otp']:
            return redirect('/reset')

        else:
            return "Wrong OTP"

    return render_template("verify.html")


# =====================
# RESET PASSWORD
# =====================

@app.route('/reset',methods=['GET','POST'])
def reset():

    email=session.get('reset_email')

    if not email:
        return redirect('/forgot')

    if request.method=='POST':

        new_password=request.form['password']

        hashed=generate_password_hash(new_password)

        conn=sqlite3.connect('users.db')
        cursor=conn.cursor()

        cursor.execute(
        "UPDATE users SET password=? WHERE email=?",
        (hashed,email)
        )

        conn.commit()
        conn.close()

        session.clear()

        return redirect('/login')

    return render_template("reset.html")


# =====================
# RUN
# =====================

if __name__=="__main__":

    app.run(host="0.0.0.0",port=10000,debug=True)