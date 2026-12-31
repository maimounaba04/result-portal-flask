# src/__init__.py
import os
import sys
from flask import Flask, g, send_from_directory, jsonify, session, redirect, url_for, request
from flask_mail import Mail
from flask_mysqldb import MySQL # Import Flask-MySQLdb
import functools
from flask_babel import Babel, _

# Flask app initialization
app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), "static"), template_folder=os.path.join(os.path.dirname(__file__), "templates"))
app.config["SECRET_KEY"] = os.urandom(24).hex()

# MySQL configurations for Flask-MySQLdb
app.config["MYSQL_HOST"] = os.getenv("DB_HOST", "localhost")
app.config["MYSQL_USER"] = os.getenv("DB_USERNAME", "root")
app.config["MYSQL_PASSWORD"] = os.getenv("DB_PASSWORD", "")
app.config["MYSQL_DB"] = os.getenv("DB_NAME", "mydb")
app.config["MYSQL_CURSORCLASS"] = "DictCursor"  # Use DictCursor for dictionary results

# Initialize Flask-MySQLdb
mysql = MySQL(app)

# Define language selector function for Babel
def get_locale():
    # First priority: URL parameter
    lang = request.args.get('lang')
    if lang in ['en', 'fr', 'ar']:
        session['lang'] = lang
        return lang
    
    # Second priority: session
    if 'lang' in session and session['lang'] in ['en', 'fr', 'ar']:
        return session['lang']
    
    # Third priority: browser request header
    return request.accept_languages.best_match(['en', 'fr', 'ar'], default='en')

# Babel configurations
app.config['BABEL_DEFAULT_LOCALE'] = 'en'
# Make path absolute to ensure translations are found from any route/blueprint
app.config['BABEL_TRANSLATION_DIRECTORIES'] = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'translations')

# Initialize Babel with locale selector
babel = Babel(app, locale_selector=get_locale)

# Make the language available in templates
@app.before_request
def before_request():
    g.lang_code = get_locale()

# Flask-Mail configuration
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False
app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME", "")
app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD", "")
app.config["MAIL_DEFAULT_SENDER"] = ("Result Management System", os.getenv("MAIL_USERNAME", ""))

mail = Mail(app)

# --- Database Connection Handling with Flask-MySQLdb ---
def get_db_connection():
    """Returns a MySQL connection for the current request context."""
    # Flask-MySQLdb provides mysql.connection which is already context-aware
    return mysql.connection

# Import and register blueprints *after* app and db helpers are defined
from src.routes.auth_routes import auth_bp
from src.routes.admin_routes import admin_bp
from src.routes.professor_routes import professor_bp
from src.routes.student_routes import student_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp, url_prefix="/admin")
app.register_blueprint(professor_bp, url_prefix="/professor")
app.register_blueprint(student_bp, url_prefix="/student")

# --- Basic Routes ---
@app.route("/db_check")
def db_check_route():
    try:
        cur = mysql.connection.cursor() # Get cursor directly from Flask-MySQLdb
        cur.execute("SELECT VERSION()")
        version = cur.fetchone()
        cur.close()
        return jsonify(db_version=version["VERSION()"], message="Flask-MySQLdb connection successful!")
    except Exception as e:
        return jsonify(error=str(e), message="Flask-MySQLdb connection failed!"), 500

@app.route("/")
def home_route():
    if "user_id" in session:
        if session.get("is_superuser"):
            return redirect(url_for("admin.admin_dashboard"))
        elif session.get("is_staff"):
            return redirect(url_for("professor.professor_dashboard"))
        else:
            return redirect(url_for("student.search_results_home"))
    return redirect(url_for("student.search_results_home"))

@app.route("/<path:path>")
def serve_static_route(path):
    static_folder_path = app.static_folder
    if static_folder_path is None:
        return "Static folder not configured", 404
    if path != "" and os.path.exists(os.path.join(static_folder_path, path)):
        return send_from_directory(static_folder_path, path)
    else:
        return "Resource not found or not a static file.", 404

# The main.py script will run app.run()