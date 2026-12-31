from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sys

# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import mysql instance from src/__init__.py for Flask-MySQLdb
from src import mysql

auth_bp = Blueprint("auth", __name__, template_folder="../templates/auth") # Assuming templates are in src/templates/auth

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        print(generate_password_hash('4645'))
        username = request.form.get("username")
        password = request.form.get("password")

        if not username or not password:
            flash("Username and password are required.", "danger")
            return render_template("login.html") # Ensure this path is correct, e.g., "auth/login.html" if in subfolder

        try:
            cur = mysql.connection.cursor()
            cur.execute("SELECT * FROM user WHERE username = %s", (username,))
            user = cur.fetchone()
            cur.close()

            if user and check_password_hash(user["password"], password):
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["is_superuser"] = user["is_superuser"]
                session["is_staff"] = user["is_staff"] # Professors are staff
                flash("Logged in successfully!", "success")
                if user["is_superuser"]:
                    return redirect(url_for("admin.admin_dashboard"))
                elif user["is_staff"]:
                    return redirect(url_for("professor.professor_dashboard"))
                else:
                    flash("Student portal not accessible via login.", "warning")
                    return redirect(url_for("student.search_results_home"))
            else:
                flash("Invalid username or password.", "danger")
        except Exception as e:
            flash(f"An error occurred: {str(e)}", "danger")
            # Log the error for debugging
            print(f"Error during login: {str(e)}")
            # Potentially redirect to an error page or back to login
            return render_template("login.html") # Or redirect(url_for(".login"))

    return render_template("login.html") # Ensure this path is correct

@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("student.search_results_home"))

# User creation is handled by admin routes, so no direct registration form here.

