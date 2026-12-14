
from flask import Flask, render_template, request, redirect, flash, session
import sqlite3
from datetime import date
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "appointment_secret"

DOCTORS = ["دکتر احمدی", "دکتر محمدی", "دکتر رضایی"]


# اتصال به دیتابیس
def get_db():
    conn = sqlite3.connect("appointments.db")
    conn.row_factory = sqlite3.Row
    return conn


# ساخت و به‌روزرسانی دیتابیس
def create_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            phone TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            doctor TEXT NOT NULL,
            UNIQUE(doctor, appointment_date, appointment_time)
        )
    """)

    columns = [
        column["name"]
        for column in conn.execute(
            "PRAGMA table_info(appointments)"
        ).fetchall()
    ]

    if "doctor" not in columns:
        conn.execute("""
            ALTER TABLE appointments
            ADD COLUMN doctor TEXT NOT NULL DEFAULT 'نامشخص'
        """)

    if "user_id" not in columns:
        conn.execute("""
            ALTER TABLE appointments
            ADD COLUMN user_id INTEGER
        """)

    conn.commit()
    conn.close()


# صفحه ثبت نام
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":
        fullname = request.form["fullname"].strip()
        phone = request.form["phone"].strip()
        password = request.form["password"]

        if not fullname or not phone or not password:
            flash("لطفاً تمام اطلاعات را وارد کنید.")
            return redirect("/register")

        if len(password) < 6:
            flash("رمز عبور باید حداقل ۶ کاراکتر باشد.")
            return redirect("/register")

        conn = get_db()

        try:
            hashed_password = generate_password_hash(password)

            conn.execute("""
                INSERT INTO users (fullname, phone, password)
                VALUES (?, ?, ?)
            """, (fullname, phone, hashed_password))

            conn.commit()
            flash("ثبت نام با موفقیت انجام شد. حالا وارد شوید.")
            return redirect("/login")

        except sqlite3.IntegrityError:
            flash("این شماره موبایل قبلاً ثبت شده است.")

        finally:
            conn.close()

    return render_template("register.html")


# صفحه ورود
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":
        phone = request.form["phone"].strip()
        password = request.form["password"]

        conn = get_db()

        user = conn.execute(
            "SELECT * FROM users WHERE phone = ?",
            (phone,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["fullname"] = user["fullname"]

            flash("با موفقیت وارد شدید.")
            return redirect("/")

        flash("شماره موبایل یا رمز عبور اشتباه است.")

    return render_template("login.html")


# خروج از حساب
@app.route("/logout")
def logout():
    session.clear()
    flash("از حساب خود خارج شدید.")
    return redirect("/")


# صفحه اصلی و ثبت نوبت
@app.route("/", methods=["GET", "POST"])
def home():

    if request.method == "POST":

        if "user_id" not in session:
            return redirect("/login")

        fullname = session["fullname"]
        phone = request.form["phone"].strip()
        doctor = request.form["doctor"]
        appointment_date = request.form["appointment_date"]
        appointment_time = request.form["appointment_time"]

        if doctor not in DOCTORS:
            flash("پزشک انتخاب‌شده معتبر نیست.")
            return redirect("/")

        if not phone or not appointment_date or not appointment_time:
            flash("لطفاً تمام اطلاعات را وارد کنید.")
            return redirect("/")

        if appointment_date < date.today().isoformat():
            flash("تاریخ انتخابی گذشته است.")
            return redirect("/")

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO appointments
                (fullname, phone, appointment_date,
                 appointment_time, doctor, user_id)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                fullname, phone, appointment_date,
                appointment_time, doctor, session["user_id"]
            ))

            conn.commit()
            flash("نوبت شما با موفقیت ثبت شد.")

        except sqlite3.IntegrityError:
            flash("این ساعت برای این پزشک قبلاً رزرو شده است.")

        finally:
            conn.close()

        return redirect("/")

    selected_doctor = request.args.get("doctor", "")

    if selected_doctor not in DOCTORS:
        selected_doctor = ""

    conn = get_db()

    if "user_id" in session:
        appointments = conn.execute("""
            SELECT * FROM appointments
            WHERE user_id = ?
            ORDER BY appointment_date, appointment_time
        """, (session["user_id"],)).fetchall()
    else:
        appointments = []

    conn.close()

    return render_template(
        "index.html",
        appointments=appointments,
        today=date.today().isoformat(),
        doctors=DOCTORS,
        selected_doctor=selected_doctor
    )


# حذف نوبت خود کاربر
@app.route("/delete/<int:appointment_id>", methods=["POST"])
def delete_appointment(appointment_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()

    conn.execute("""
        DELETE FROM appointments
        WHERE id = ? AND user_id = ?
    """, (appointment_id, session["user_id"]))

    conn.commit()
    conn.close()

    flash("نوبت حذف شد.")
    return redirect("/")


if __name__ == "__main__":
    create_database()
    app.run(debug=True)
