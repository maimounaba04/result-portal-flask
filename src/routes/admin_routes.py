from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
import functools
import os
import sys

# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import mysql instance from src/__init__.py for Flask-MySQLdb
from src import mysql

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin", static_folder="../static")

# --- Decorators ---
def login_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped_view

def admin_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("is_superuser"):
            flash("You do not have permission to access this page.", "danger")
            return redirect(url_for("auth.login")) # Or a general access denied page
        return view(**kwargs)
    return wrapped_view

# --- Admin Dashboard ---
# --- Enhanced Admin Dashboard Function ---
@admin_bp.route("/dashboard")
@login_required
@admin_required
def admin_dashboard():
    cur = mysql.connection.cursor()
    
    # Get current academic year
    cur.execute("SELECT annee FROM annee_scolaire WHERE current = 1 LIMIT 1")
    current_year_result = cur.fetchone()
    current_year = current_year_result['annee'] if current_year_result else "2024-2025"
    
    # Get counts for dashboard stats
    cur.execute("SELECT COUNT(*) as count FROM user")
    user_count = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM etudiant")
    student_count = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM matiere")
    subject_count = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM resultat")
    result_count = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM professeur")
    professor_count = cur.fetchone()['count']
    
    # Get student distribution by speciality
    cur.execute("""
        SELECT s.name as label, COUNT(e.id) as value
        FROM etudiant e
        JOIN specialite s ON e.specialite_id = s.id
        GROUP BY e.specialite_id
        ORDER BY value DESC
    """)
    speciality_distribution = cur.fetchall()
    speciality_labels = [item['label'] for item in speciality_distribution]
    speciality_data = [item['value'] for item in speciality_distribution]
    
    # Get grade distribution
    cur.execute("""
        SELECT 
            CASE 
                WHEN note >= 18 THEN 'A+'
                WHEN note >= 16 THEN 'A'
                WHEN note >= 14 THEN 'B'
                WHEN note >= 12 THEN 'C'
                WHEN note >= 10 THEN 'D'
                ELSE 'F'
            END as label,
            COUNT(*) as value
        FROM resultat
        GROUP BY label
        ORDER BY 
            CASE label
                WHEN 'A+' THEN 1
                WHEN 'A' THEN 2
                WHEN 'B' THEN 3
                WHEN 'C' THEN 4
                WHEN 'D' THEN 5
                WHEN 'F' THEN 6
            END
    """)
    grade_distribution = cur.fetchall()
    grade_labels = [item['label'] for item in grade_distribution]
    grade_data = [item['value'] for item in grade_distribution]
    
    # Get subject performance
    cur.execute("""
        SELECT m.nom_matiere as label, ROUND(AVG(r.note), 2) as value
        FROM resultat r
        JOIN matiere m ON r.matiere_id = m.id
        GROUP BY r.matiere_id
        ORDER BY value DESC
        LIMIT 8
    """)
    subject_performance = cur.fetchall()
    subject_labels = [item['label'] for item in subject_performance]
    subject_data = [item['value'] for item in subject_performance]
    
    # Get result view status
    cur.execute("""
        SELECT 
            CASE 
                WHEN viewed = 1 THEN 'Viewed'
                ELSE 'Not Viewed'
            END as label,
            COUNT(*) as value
        FROM resultat
        GROUP BY viewed
    """)
    view_status = cur.fetchall()
    view_labels = [item['label'] for item in view_status]
    view_data = [item['value'] for item in view_status]
    
    # Get result trends (last 6 months)
    cur.execute("""
        SELECT 
            DATE_FORMAT(date_enregistrement, '%b %Y') as label,
            COUNT(*) as value
        FROM resultat
        WHERE date_enregistrement >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY label
        ORDER BY date_enregistrement
    """)
    monthly_trends = cur.fetchall()
    monthly_labels = [item['label'] for item in monthly_trends]
    monthly_data = [item['value'] for item in monthly_trends]
    
    # Get top performing students
    cur.execute("""
        SELECT 
            CONCAT(e.prenom, ' ', e.nom) as student_name,
            s.name as speciality,
            ROUND(AVG(r.note), 2) as avg_score
        FROM resultat r
        JOIN etudiant e ON r.etudiant_id = e.id
        JOIN specialite s ON e.specialite_id = s.id
        GROUP BY r.etudiant_id
        ORDER BY avg_score DESC
        LIMIT 5
    """)
    top_students = cur.fetchall()
    
    # Get recent activities (last 5)
    cur.execute("""
        SELECT 
            DATE_FORMAT(r.date_enregistrement, '%Y-%m-%d %H:%i') as date,
            CONCAT(p.prenom, ' ', p.nom) as user,
            'Added result' as action,
            CONCAT(m.nom_matiere, ' for ', e.prenom, ' ', e.nom) as details
        FROM resultat r
        JOIN professeur p ON r.professeur_id = p.id
        JOIN matiere m ON r.matiere_id = m.id
        JOIN etudiant e ON r.etudiant_id = e.id
        ORDER BY r.date_enregistrement DESC
        LIMIT 5
    """)
    recent_activities = cur.fetchall()
    
    cur.close()
    
    # Compile chart data
    chart_data = {
        'speciality_labels': speciality_labels,
        'speciality_data': speciality_data,
        'grade_labels': grade_labels,
        'grade_data': grade_data,
        'subject_labels': subject_labels,
        'subject_data': subject_data,
        'view_labels': view_labels,
        'view_data': view_data,
        'monthly_labels': monthly_labels,
        'monthly_data': monthly_data
    }
    
    return render_template(
        'admin_dashboard.html',
        username=session.get('username'),
        current_year=current_year,
        user_count=user_count,
        student_count=student_count,
        subject_count=subject_count,
        result_count=result_count,
        professor_count=professor_count,
        top_students=top_students,
        recent_activities=recent_activities,
        chart_data=chart_data
    )

# --- User Management (CRUD for User table) ---
@admin_bp.route("/users")
@login_required
@admin_required
def manage_users():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, username, email, is_active, is_staff, is_superuser, date_joined, last_login FROM user ORDER BY id")
    users = cur.fetchall()
    cur.close()
    return render_template("manage_users.html", users=users)

@admin_bp.route("/users/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_user():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        email = request.form.get("email")
        is_staff = "is_staff" in request.form
        is_superuser = "is_superuser" in request.form
        is_active = "is_active" in request.form

        if not username or not password or not email:
            flash("Username, password, and email are required.", "danger")
        else:
            hashed_password = generate_password_hash(password)
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO user (username, password, email, is_staff, is_superuser, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
                            (username, hashed_password, email, is_staff, is_superuser, is_active))
                mysql.connection.commit()
                user_id = cur.lastrowid
                cur.close()
                flash(f"User {username} created successfully!", "success")
                if is_staff and not is_superuser:
                    flash(f"User {username} created. Please create their professor profile.", "info")
                return redirect(url_for("admin.manage_users"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating user: {str(e)}", "danger")
    return render_template("create_user.html")

@admin_bp.route("/users/edit/<int:user_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_user(user_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, username, email, is_active, is_staff, is_superuser FROM user WHERE id = %s", (user_id,))
    user = cur.fetchone()
    cur.close()

    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.manage_users"))

    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password") 
        is_staff = "is_staff" in request.form
        is_superuser = "is_superuser" in request.form
        is_active = "is_active" in request.form

        if not username or not email:
            flash("Username and email are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                if password:
                    hashed_password = generate_password_hash(password)
                    cur.execute("UPDATE user SET username=%s, email=%s, password=%s, is_staff=%s, is_superuser=%s, is_active=%s WHERE id=%s",
                                (username, email, hashed_password, is_staff, is_superuser, is_active, user_id))
                else:
                    cur.execute("UPDATE user SET username=%s, email=%s, is_staff=%s, is_superuser=%s, is_active=%s WHERE id=%s",
                                (username, email, is_staff, is_superuser, is_active, user_id))
                mysql.connection.commit()
                cur.close()
                flash(f"User {username} updated successfully!", "success")
                return redirect(url_for("admin.manage_users"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating user: {str(e)}", "danger")
    return render_template("edit_user.html", user=user)

@admin_bp.route("/users/delete/<int:user_id>", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot delete yourself.", "danger")
        return redirect(url_for("admin.manage_users"))
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT id FROM professeur WHERE user_id = %s", (user_id,))
        prof = cur.fetchone()
        if prof:
            cur.execute("DELETE FROM professeur_matieres WHERE professeur_id = %s", (prof["id"],))
            cur.execute("DELETE FROM professeur WHERE user_id = %s", (user_id,))

        cur.execute("DELETE FROM user WHERE id = %s", (user_id,))
        mysql.connection.commit()
        cur.close()
        flash("User deleted successfully!", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting user: {str(e)}", "danger")
    return redirect(url_for("admin.manage_users"))

# --- Annee Scolaire Management ---
@admin_bp.route("/annees_scolaires")
@login_required
@admin_required
def manage_annees_scolaires():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, annee, current FROM annee_scolaire ORDER BY annee DESC")
    annees = cur.fetchall()
    cur.close()
    return render_template("manage_annees_scolaires.html", annees=annees)

@admin_bp.route("/annees_scolaires/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_annee_scolaire():
    if request.method == "POST":
        annee = request.form.get("annee")
        current = "current" in request.form
        if not annee:
            flash("School year (annee) is required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                if current:
                    cur.execute("UPDATE annee_scolaire SET current = FALSE WHERE current = TRUE")
                cur.execute("INSERT INTO annee_scolaire (annee, current) VALUES (%s, %s)", (annee, current))
                mysql.connection.commit()
                cur.close()
                flash(f"School year {annee} created successfully!", "success")
                return redirect(url_for("admin.manage_annees_scolaires"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating school year: {str(e)}", "danger")
    return render_template("create_annee_scolaire.html")

@admin_bp.route("/annees_scolaires/edit/<int:annee_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_annee_scolaire(annee_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, annee, current FROM annee_scolaire WHERE id = %s", (annee_id,))
    annee_scolaire = cur.fetchone()
    cur.close()

    if not annee_scolaire:
        flash("School year not found.", "danger")
        return redirect(url_for("admin.manage_annees_scolaires"))

    if request.method == "POST":
        annee = request.form.get("annee")
        current = "current" in request.form
        if not annee:
            flash("School year (annee) is required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                if current:
                    cur.execute("UPDATE annee_scolaire SET current = FALSE WHERE current = TRUE AND id != %s", (annee_id,))
                cur.execute("UPDATE annee_scolaire SET annee=%s, current=%s WHERE id=%s", (annee, current, annee_id))
                mysql.connection.commit()
                cur.close()
                flash(f"School year {annee} updated successfully!", "success")
                return redirect(url_for("admin.manage_annees_scolaires"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating school year: {str(e)}", "danger")
    return render_template("edit_annee_scolaire.html", annee_scolaire=annee_scolaire)

@admin_bp.route("/annees_scolaires/delete/<int:annee_id>", methods=["POST"])
@login_required
@admin_required
def delete_annee_scolaire(annee_id):
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT COUNT(*) as count FROM niveau WHERE annee_scolaire_id = %s", (annee_id,))
        dependency = cur.fetchone()
        if dependency and dependency["count"] > 0:
            flash("Cannot delete school year as it has associated levels. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM annee_scolaire WHERE id = %s", (annee_id,))
            mysql.connection.commit()
            flash("School year deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting school year: {str(e)}", "danger")
    return redirect(url_for("admin.manage_annees_scolaires"))

# --- Specialite Management ---
@admin_bp.route("/specialites")
@login_required
@admin_required
def manage_specialites():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name, code FROM specialite ORDER BY name")
    specialites = cur.fetchall()
    cur.close()
    return render_template("manage_specialites.html", specialites=specialites)

@admin_bp.route("/specialites/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_specialite():
    if request.method == "POST":
        name = request.form.get("name")
        code = request.form.get("code")
        if not name or not code:
            flash("Speciality name and code are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO specialite (name, code) VALUES (%s, %s)", (name, code))
                mysql.connection.commit()
                cur.close()
                flash(f"Speciality {name} created successfully!", "success")
                return redirect(url_for("admin.manage_specialites"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating speciality: {str(e)}", "danger")
    return render_template("create_specialite.html")

@admin_bp.route("/specialites/edit/<int:specialite_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_specialite(specialite_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name, code FROM specialite WHERE id = %s", (specialite_id,))
    specialite = cur.fetchone()
    cur.close()

    if not specialite:
        flash("Speciality not found.", "danger")
        return redirect(url_for("admin.manage_specialites"))

    if request.method == "POST":
        name = request.form.get("name")
        code = request.form.get("code")
        if not name or not code:
            flash("Speciality name and code are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE specialite SET name=%s, code=%s WHERE id=%s", (name, code, specialite_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Speciality {name} updated successfully!", "success")
                return redirect(url_for("admin.manage_specialites"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating speciality: {str(e)}", "danger")
    return render_template("edit_specialite.html", specialite=specialite)

@admin_bp.route("/specialites/delete/<int:specialite_id>", methods=["POST"])
@login_required
@admin_required
def delete_specialite(specialite_id):
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT COUNT(*) as count FROM matiere WHERE specialite_id = %s", (specialite_id,))
        matiere_dependency = cur.fetchone()
        cur.execute("SELECT COUNT(*) as count FROM etudiant WHERE specialite_id = %s", (specialite_id,))
        etudiant_dependency = cur.fetchone()
        if (matiere_dependency and matiere_dependency["count"] > 0) or \
           (etudiant_dependency and etudiant_dependency["count"] > 0):
            flash("Cannot delete speciality as it has associated subjects or students. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM specialite WHERE id = %s", (specialite_id,))
            mysql.connection.commit()
            flash("Speciality deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting speciality: {str(e)}", "danger")
    return redirect(url_for("admin.manage_specialites"))

# --- Niveau Management ---
@admin_bp.route("/niveaux")
@login_required
@admin_required
def manage_niveaux():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT n.id, n.nom_niveau, a.annee AS annee_scolaire, n.annee_scolaire_id
        FROM niveau n
        JOIN annee_scolaire a ON n.annee_scolaire_id = a.id
        ORDER BY a.annee DESC, n.nom_niveau
    """)
    niveaux = cur.fetchall()
    cur.execute("SELECT id, annee FROM annee_scolaire ORDER BY annee DESC")
    annees_scolaires = cur.fetchall()
    cur.close()
    return render_template("manage_niveaux.html", niveaux=niveaux, annees_scolaires=annees_scolaires)

@admin_bp.route("/niveaux/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_niveau():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, annee FROM annee_scolaire ORDER BY annee DESC")
    annees_scolaires = cur.fetchall()
    cur.close()

    if request.method == "POST":
        nom_niveau = request.form.get("nom_niveau")
        annee_scolaire_id = request.form.get("annee_scolaire_id")
        if not nom_niveau or not annee_scolaire_id:
            flash("Level name and school year are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO niveau (nom_niveau, annee_scolaire_id) VALUES (%s, %s)", (nom_niveau, annee_scolaire_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Level {nom_niveau} created successfully!", "success")
                return redirect(url_for("admin.manage_niveaux"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating level: {str(e)}", "danger")
    return render_template("create_niveau.html", annees_scolaires=annees_scolaires)

@admin_bp.route("/niveaux/edit/<int:niveau_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_niveau(niveau_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nom_niveau, annee_scolaire_id FROM niveau WHERE id = %s", (niveau_id,))
    niveau = cur.fetchone()
    cur.execute("SELECT id, annee FROM annee_scolaire ORDER BY annee DESC")
    annees_scolaires = cur.fetchall()
    cur.close()

    if not niveau:
        flash("Level not found.", "danger")
        return redirect(url_for("admin.manage_niveaux"))

    if request.method == "POST":
        nom_niveau = request.form.get("nom_niveau")
        annee_scolaire_id = request.form.get("annee_scolaire_id")
        if not nom_niveau or not annee_scolaire_id:
            flash("Level name and school year are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE niveau SET nom_niveau=%s, annee_scolaire_id=%s WHERE id=%s", (nom_niveau, annee_scolaire_id, niveau_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Level {nom_niveau} updated successfully!", "success")
                return redirect(url_for("admin.manage_niveaux"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating level: {str(e)}", "danger")
    return render_template("edit_niveau.html", niveau=niveau, annees_scolaires=annees_scolaires)

@admin_bp.route("/niveaux/delete/<int:niveau_id>", methods=["POST"])
@login_required
@admin_required
def delete_niveau(niveau_id):
    try:
        cur = mysql.connection.cursor()
        # Check for dependencies in matiere and etudiant tables
        cur.execute("SELECT COUNT(*) as count FROM matiere WHERE niveau_id = %s", (niveau_id,))
        matiere_dependency = cur.fetchone()
        cur.execute("SELECT COUNT(*) as count FROM etudiant WHERE niveau_id = %s", (niveau_id,))
        etudiant_dependency = cur.fetchone()

        if (matiere_dependency and matiere_dependency["count"] > 0) or \
           (etudiant_dependency and etudiant_dependency["count"] > 0):
            flash("Cannot delete level as it has associated subjects or students. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM niveau WHERE id = %s", (niveau_id,))
            mysql.connection.commit()
            flash("Level deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting level: {str(e)}", "danger")
    return redirect(url_for("admin.manage_niveaux"))

# --- Semestre Management ---
@admin_bp.route("/semestres")
@login_required
@admin_required
def manage_semestres():
    cur = mysql.connection.cursor()
    cur.execute("SELECT semestre.id, nom_semestre,annee as annee_scolaire FROM semestre,annee_scolaire ORDER BY nom_semestre")
    semestres = cur.fetchall()
    cur.close()
    return render_template("manage_semestres.html", semestres=semestres)

@admin_bp.route("/semestres/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_semestre():
    if request.method == "POST":
        nom_semestre = request.form.get("nom_semestre")
        if not nom_semestre:
            flash("Semester name is required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO semestre (nom_semestre) VALUES (%s)", (nom_semestre,))
                mysql.connection.commit()
                cur.close()
                flash(f"Semester {nom_semestre} created successfully!", "success")
                return redirect(url_for("admin.manage_semestres"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating semester: {str(e)}", "danger")
    return render_template("create_semestre.html")

@admin_bp.route("/semestres/edit/<int:semestre_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_semestre(semestre_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nom_semestre FROM semestre WHERE id = %s", (semestre_id,))
    semestre = cur.fetchone()
    cur.close()

    if not semestre:
        flash("Semester not found.", "danger")
        return redirect(url_for("admin.manage_semestres"))

    if request.method == "POST":
        nom_semestre = request.form.get("nom_semestre")
        if not nom_semestre:
            flash("Semester name is required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE semestre SET nom_semestre=%s WHERE id=%s", (nom_semestre, semestre_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Semester {nom_semestre} updated successfully!", "success")
                return redirect(url_for("admin.manage_semestres"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating semester: {str(e)}", "danger")
    return render_template("edit_semestre.html", semestre=semestre)

@admin_bp.route("/semestres/delete/<int:semestre_id>", methods=["POST"])
@login_required
@admin_required
def delete_semestre(semestre_id):
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT COUNT(*) as count FROM matiere WHERE semestre_id = %s", (semestre_id,))
        dependency = cur.fetchone()
        if dependency and dependency["count"] > 0:
            flash("Cannot delete semester as it has associated subjects. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM semestre WHERE id = %s", (semestre_id,))
            mysql.connection.commit()
            flash("Semester deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting semester: {str(e)}", "danger")
    return redirect(url_for("admin.manage_semestres"))

# --- Matiere Management ---
@admin_bp.route("/matieres")
@login_required
@admin_required
def manage_matieres():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT m.id, m.nom_matiere, m.code_matiere, m.credit, 
               s.name AS specialite_nom, n.nom_niveau, sem.nom_semestre
        FROM matiere m
        JOIN specialite s ON m.specialite_id = s.id
        JOIN niveau n ON m.niveau_id = n.id
        JOIN semestre sem ON m.semestre_id = sem.id
        ORDER BY m.nom_matiere
    """)
    matieres = cur.fetchall()
    cur.close()
    return render_template("manage_matieres.html", matieres=matieres)

@admin_bp.route("/matieres/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_matiere():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name FROM specialite ORDER BY name")
    specialites = cur.fetchall()
    cur.execute("SELECT n.id, n.nom_niveau, ans.annee FROM niveau n JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY n.nom_niveau")
    niveaux = cur.fetchall()
    cur.execute("SELECT id, nom_semestre FROM semestre ORDER BY nom_semestre")
    semestres = cur.fetchall()
    cur.close()

    if request.method == "POST":
        nom_matiere = request.form.get("nom_matiere")
        code_matiere = request.form.get("code_matiere")
        credit = request.form.get("credit")
        specialite_id = request.form.get("specialite_id")
        niveau_id = request.form.get("niveau_id")
        semestre_id = request.form.get("semestre_id")

        if not all([nom_matiere, code_matiere, credit, specialite_id, niveau_id, semestre_id]):
            flash("All fields are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO matiere (nom_matiere, code_matiere, credit, specialite_id, niveau_id, semestre_id) VALUES (%s, %s, %s, %s, %s, %s)",
                            (nom_matiere, code_matiere, credit, specialite_id, niveau_id, semestre_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Subject {nom_matiere} created successfully!", "success")
                return redirect(url_for("admin.manage_matieres"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating subject: {str(e)}", "danger")
    return render_template("create_matiere.html", specialites=specialites, niveaux=niveaux, semestres=semestres)

@admin_bp.route("/matieres/edit/<int:matiere_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_matiere(matiere_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM matiere WHERE id = %s", (matiere_id,))
    matiere = cur.fetchone()
    cur.execute("SELECT id, name FROM specialite ORDER BY name")
    specialites = cur.fetchall()
    cur.execute("SELECT n.id, n.nom_niveau, ans.annee FROM niveau n JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY n.nom_niveau") # Only current year levels
    niveaux = cur.fetchall()
    cur.execute("SELECT id, nom_semestre FROM semestre ORDER BY nom_semestre")
    semestres = cur.fetchall()
    cur.close()

    if not matiere:
        flash("Subject not found.", "danger")
        return redirect(url_for("admin.manage_matieres"))

    if request.method == "POST":
        nom_matiere = request.form.get("nom_matiere")
        code_matiere = request.form.get("code_matiere")
        credit = request.form.get("credit")
        specialite_id = request.form.get("specialite_id")
        niveau_id = request.form.get("niveau_id")
        semestre_id = request.form.get("semestre_id")

        if not all([nom_matiere, code_matiere, credit, specialite_id, niveau_id, semestre_id]):
            flash("All fields are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE matiere SET nom_matiere=%s, code_matiere=%s, credit=%s, specialite_id=%s, niveau_id=%s, semestre_id=%s WHERE id=%s",
                            (nom_matiere, code_matiere, credit, specialite_id, niveau_id, semestre_id, matiere_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Subject {nom_matiere} updated successfully!", "success")
                return redirect(url_for("admin.manage_matieres"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating subject: {str(e)}", "danger")
    return render_template("edit_matiere.html", matiere=matiere, specialites=specialites, niveaux=niveaux, semestres=semestres)

@admin_bp.route("/matieres/delete/<int:matiere_id>", methods=["POST"])
@login_required
@admin_required
def delete_matiere(matiere_id):
    try:
        cur = mysql.connection.cursor()
        # Check dependencies: professeur_matieres, resultat
        cur.execute("SELECT COUNT(*) as count FROM professeur_matieres WHERE matiere_id = %s", (matiere_id,))
        prof_dep = cur.fetchone()
        cur.execute("SELECT COUNT(*) as count FROM resultat WHERE matiere_id = %s", (matiere_id,))
        res_dep = cur.fetchone()

        if (prof_dep and prof_dep["count"] > 0) or (res_dep and res_dep["count"] > 0):
            flash("Cannot delete subject as it is assigned to professors or has results. Remove associations first.", "danger")
        else:
            cur.execute("DELETE FROM matiere WHERE id = %s", (matiere_id,))
            mysql.connection.commit()
            flash("Subject deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting subject: {str(e)}", "danger")
    return redirect(url_for("admin.manage_matieres"))

# --- Professeur Management ---
@admin_bp.route("/professeurs")
@login_required
@admin_required
def manage_professeurs():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.id, p.nom, p.prenom, p.email_prof, p.telephone, u.username AS user_username
        FROM professeur p
        LEFT JOIN user u ON p.user_id = u.id
        ORDER BY p.nom, p.prenom
    """)
    professeurs = cur.fetchall()
    cur.close()
    return render_template("manage_professeurs.html", professeurs=professeurs)

@admin_bp.route("/professeurs/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_professeur():
    cur = mysql.connection.cursor()
    # Get users who are staff but not superusers and not already linked to a professor profile
    cur.execute("""
        SELECT u.id, u.username 
        FROM user u 
        LEFT JOIN professeur p ON u.id = p.user_id
        WHERE u.is_staff = TRUE AND u.is_superuser = FALSE AND p.id IS NULL
        ORDER BY u.username
    """)
    available_users = cur.fetchall()
    cur.close()

    if request.method == "POST":
        nom = request.form.get("nom")
        prenom = request.form.get("prenom")
        email_prof = request.form.get("email_prof")
        telephone = request.form.get("telephone")
        user_id = request.form.get("user_id")

        if not all([nom, prenom, email_prof, user_id]):
            flash("Name, surname, professional email, and linked user account are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO professeur (nom, prenom, email_prof, telephone, user_id) VALUES (%s, %s, %s, %s, %s)",
                            (nom, prenom, email_prof, telephone, user_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Professor {prenom} {nom} created successfully!", "success")
                return redirect(url_for("admin.manage_professeurs"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating professor: {str(e)}", "danger")
    return render_template("create_professeur.html", available_users=available_users)

@admin_bp.route("/professeurs/edit/<int:professeur_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_professeur(professeur_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM professeur WHERE id = %s", (professeur_id,))
    professeur = cur.fetchone()
    # Get users who are staff but not superusers, AND either not linked OR linked to THIS professor
    cur.execute("""
        SELECT u.id, u.username 
        FROM user u 
        LEFT JOIN professeur p ON u.id = p.user_id
        WHERE u.is_staff = TRUE AND u.is_superuser = FALSE AND (p.id IS NULL OR p.id = %s)
        ORDER BY u.username
    """, (professeur_id,))
    available_users = cur.fetchall()
    cur.close()

    if not professeur:
        flash("Professor not found.", "danger")
        return redirect(url_for("admin.manage_professeurs"))

    if request.method == "POST":
        nom = request.form.get("nom")
        prenom = request.form.get("prenom")
        email_prof = request.form.get("email_prof")
        telephone = request.form.get("telephone")
        user_id = request.form.get("user_id")

        if not all([nom, prenom, email_prof, user_id]):
            flash("Name, surname, professional email, and linked user account are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE professeur SET nom=%s, prenom=%s, email_prof=%s, telephone=%s, user_id=%s WHERE id=%s",
                            (nom, prenom, email_prof, telephone, user_id, professeur_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Professor {prenom} {nom} updated successfully!", "success")
                return redirect(url_for("admin.manage_professeurs"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating professor: {str(e)}", "danger")
    return render_template("edit_professeur.html", professeur=professeur, available_users=available_users)

@admin_bp.route("/professeurs/delete/<int:professeur_id>", methods=["POST"])
@login_required
@admin_required
def delete_professeur(professeur_id):
    try:
        cur = mysql.connection.cursor()
        # Check dependencies: professeur_matieres
        cur.execute("SELECT COUNT(*) as count FROM professeur_matieres WHERE professeur_id = %s", (professeur_id,))
        dependency = cur.fetchone()
        if dependency and dependency["count"] > 0:
            flash("Cannot delete professor as they have assigned subjects. Remove assignments first.", "danger")
        else:
            cur.execute("DELETE FROM professeur WHERE id = %s", (professeur_id,))
            mysql.connection.commit()
            flash("Professor deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting professor: {str(e)}", "danger")
    return redirect(url_for("admin.manage_professeurs"))

# --- Professeur-Matiere Assignment ---
@admin_bp.route("/professeurs/<int:professeur_id>/matieres", methods=["GET", "POST"])
@login_required
@admin_required
def manage_professeur_matieres(professeur_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nom, prenom FROM professeur WHERE id = %s", (professeur_id,))
    professeur = cur.fetchone()

    if not professeur:
        flash("Professor not found.", "danger")
        return redirect(url_for("admin.manage_professeurs"))

    # Get currently assigned matieres
    cur.execute("""
        SELECT m.id, m.nom_matiere, m.code_matiere
        FROM matiere m
        JOIN professeur_matieres pm ON m.id = pm.matiere_id
        WHERE pm.professeur_id = %s
        ORDER BY m.nom_matiere
    """, (professeur_id,))
    assigned_matieres = cur.fetchall()

    # Get matieres not yet assigned to this professor (for the current school year's levels)
    cur.execute("""
        SELECT m.id, m.nom_matiere, m.code_matiere, n.nom_niveau, s.name as specialite_nom
        FROM matiere m
        JOIN niveau n ON m.niveau_id = n.id
        JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id
        JOIN specialite s ON m.specialite_id = s.id
        WHERE ans.current = TRUE AND m.id NOT IN (SELECT matiere_id FROM professeur_matieres WHERE professeur_id = %s)
        ORDER BY s.name, n.nom_niveau, m.nom_matiere
    """, (professeur_id,))
    available_matieres = cur.fetchall()
    print(available_matieres)
    cur.close()

    if request.method == "POST":
        matiere_ids_to_assign = request.form.getlist("matiere_ids")
        try:
            cur = mysql.connection.cursor()
            # Clear existing assignments for this professor first
            cur.execute("DELETE FROM professeur_matieres WHERE professeur_id = %s", (professeur_id,))
            # Add new assignments
            if matiere_ids_to_assign:
                for matiere_id in matiere_ids_to_assign:
                    cur.execute("INSERT INTO professeur_matieres (professeur_id, matiere_id) VALUES (%s, %s)", (professeur_id, matiere_id))
            mysql.connection.commit()
            cur.close()
            flash("Professor's subjects updated successfully!", "success")
            return redirect(url_for("admin.manage_professeur_matieres", professeur_id=professeur_id))
        except Exception as e:
            mysql.connection.rollback()
            flash(f"Error updating professor's subjects: {str(e)}", "danger")
    
    return render_template("manage_professeur_matieres.html", 
                           professeur=professeur, 
                           assigned_matieres=assigned_matieres, 
                           available_matieres=available_matieres)

# --- Etudiant Management ---
@admin_bp.route("/etudiants")
@login_required
@admin_required
def manage_etudiants():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT e.id, e.matricule, e.nom, e.prenom, e.date_naissance, e.lieu_naissance, e.email_etudiant, e.telephone_etudiant,
               s.name AS specialite_nom, n.nom_niveau, ans.annee AS annee_scolaire, e.nni
        FROM etudiant e
        JOIN specialite s ON e.specialite_id = s.id
        JOIN niveau n ON e.niveau_id = n.id
        JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id
        WHERE ans.current = TRUE  -- Only show students from the current school year by default
        ORDER BY e.nom, e.prenom
    """)
    etudiants = cur.fetchall()
    cur.close()
    return render_template("manage_etudiants.html", etudiants=etudiants)

@admin_bp.route("/etudiants/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_etudiant():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name FROM specialite ORDER BY name")
    specialites = cur.fetchall()
    cur.execute("SELECT n.id, n.nom_niveau, ans.annee FROM niveau n JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY n.nom_niveau")
    niveaux = cur.fetchall()
    cur.close()

    if request.method == "POST":
        matricule = request.form.get("matricule")
        nom = request.form.get("nom")
        prenom = request.form.get("prenom")
        date_naissance = request.form.get("date_naissance")
        lieu_naissance = request.form.get("lieu_naissance")
        email_etudiant = request.form.get("email_etudiant")
        telephone_etudiant = request.form.get("telephone_etudiant")
        specialite_id = request.form.get("specialite_id")
        nni = request.form.get("nni")
        niveau_id = request.form.get("niveau_id")

        if not all([matricule, nom, prenom, date_naissance, specialite_id, niveau_id,nni]):
            flash("Matricule, name, surname, birth date, speciality, and level are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO etudiant (matricule,nni, nom, prenom, date_naissance, lieu_naissance, email_etudiant, telephone_etudiant, specialite_id, niveau_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s,%s)",
                            (matricule,nni, nom, prenom, date_naissance, lieu_naissance, email_etudiant, telephone_etudiant, specialite_id, niveau_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Student {prenom} {nom} created successfully!", "success")
                return redirect(url_for("admin.manage_etudiants"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating student: {str(e)}", "danger")
    return render_template("create_etudiant.html", specialites=specialites, niveaux=niveaux)

import pandas as pd
from flask import request, jsonify, flash, redirect, url_for
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import re

# Add this route to your admin blueprint
@admin_bp.route("/upload_students_excel", methods=["POST"])
@login_required
@admin_required
def upload_students_excel():
    try:
        # Check if file was uploaded
        if 'excel_file' not in request.files:
            return jsonify({'success': False, 'message': 'No file uploaded'})
        
        file = request.files['excel_file']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'})
        
        # Validate file extension
        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            return jsonify({'success': False, 'message': 'Invalid file format. Please upload .xlsx or .xls file'})
        
        # Read Excel file
        try:
            df = pd.read_excel(file)
        except Exception as e:
            return jsonify({'success': False, 'message': f'Error reading Excel file: {str(e)}'})
        
        # Validate required columns
        required_columns = [
            'matricule', 'nni', 'nom', 'prenom', 'email_etudiant', 
            'telephone_etudiant', 'date_naissance', 'lieu_naissance', 'niveau_id'
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            return jsonify({
                'success': False, 
                'message': f'Missing required columns: {", ".join(missing_columns)}'
            })
        
        # Check if DataFrame is empty
        if df.empty:
            return jsonify({'success': False, 'message': 'Excel file is empty'})
        
        # Validate data and prepare for insertion
        cur = mysql.connection.cursor()
        successful_imports = 0
        errors = []
        
        # Email validation pattern
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        for index, row in df.iterrows():
            try:
                # Skip completely empty rows
                if row.isna().all():
                    continue
                
                # Validate required fields (matricule, nni, nom, prenom, niveau_id are mandatory)
                if (pd.isna(row['matricule']) or pd.isna(row['nni']) or 
                    pd.isna(row['nom']) or pd.isna(row['prenom']) or 
                    pd.isna(row['niveau_id'])):
                    errors.append(f"Row {index + 2}: Missing required fields (matricule, nni, nom, prenom, niveau_id)")
                    continue
                
                # Clean and validate matricule
                matricule = str(row['matricule']).strip()
                if not matricule:
                    errors.append(f"Row {index + 2}: Matricule cannot be empty")
                    continue
                
                # Validate matricule uniqueness
                cur.execute("SELECT id FROM etudiant WHERE matricule = %s", (matricule,))
                if cur.fetchone():
                    errors.append(f"Row {index + 2}: Matricule '{matricule}' already exists")
                    continue
                
                # Clean and validate NNI
                nni = str(row['nni']).strip()
                if not nni:
                    errors.append(f"Row {index + 2}: NNI cannot be empty")
                    continue
                
                # Validate NNI uniqueness
                cur.execute("SELECT id FROM etudiant WHERE nni = %s", (nni,))
                if cur.fetchone():
                    errors.append(f"Row {index + 2}: NNI '{nni}' already exists")
                    continue
                
                # Validate and convert niveau_id
                try:
                    niveau_id = int(float(row['niveau_id']))
                except (ValueError, TypeError):
                    errors.append(f"Row {index + 2}: Invalid niveau_id '{row['niveau_id']}' - must be a number")
                    continue
                
                # Validate niveau_id exists
                cur.execute("SELECT id FROM niveau WHERE id = %s", (niveau_id,))
                if not cur.fetchone():
                    errors.append(f"Row {index + 2}: Invalid niveau_id '{niveau_id}' - level does not exist")
                    continue
                
                # Clean required text fields
                nom = str(row['nom']).strip() if not pd.isna(row['nom']) else ''
                prenom = str(row['prenom']).strip() if not pd.isna(row['prenom']) else ''
                
                if not nom or not prenom:
                    errors.append(f"Row {index + 2}: Name and surname cannot be empty")
                    continue
                
                # Process optional fields
                # Email validation
                email_etudiant = None
                if not pd.isna(row['email_etudiant']):
                    email_str = str(row['email_etudiant']).strip()
                    if email_str:
                        if not re.match(email_pattern, email_str):
                            errors.append(f"Row {index + 2}: Invalid email format '{email_str}'")
                            continue
                        email_etudiant = email_str
                
                # Telephone
                telephone_etudiant = None
                if not pd.isna(row['telephone_etudiant']):
                    telephone_str = str(row['telephone_etudiant']).strip()
                    if telephone_str and telephone_str.lower() != 'nan':
                        telephone_etudiant = telephone_str
                
                # Place of birth
                lieu_naissance = None
                if not pd.isna(row['lieu_naissance']):
                    lieu_str = str(row['lieu_naissance']).strip()
                    if lieu_str and lieu_str.lower() != 'nan':
                        lieu_naissance = lieu_str
                
                # Process date_naissance
                date_naissance = None
                if not pd.isna(row['date_naissance']):
                    try:
                        if isinstance(row['date_naissance'], str):
                            date_str = row['date_naissance'].strip()
                            if date_str:
                                # Try multiple date formats
                                for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%Y/%m/%d']:
                                    try:
                                        date_naissance = datetime.strptime(date_str, fmt).date()
                                        break
                                    except ValueError:
                                        continue
                                if date_naissance is None:
                                    errors.append(f"Row {index + 2}: Invalid date format for date_naissance '{date_str}'. Use YYYY-MM-DD")
                                    continue
                        else:
                            # Handle pandas datetime objects
                            if hasattr(row['date_naissance'], 'date'):
                                date_naissance = row['date_naissance'].date()
                            else:
                                date_naissance = row['date_naissance']
                    except (ValueError, AttributeError, TypeError) as e:
                        errors.append(f"Row {index + 2}: Invalid date format for date_naissance. Use YYYY-MM-DD")
                        continue
                
                # Insert the student record
                cur.execute("""
                    INSERT INTO etudiant 
                    (matricule, nni, nom, prenom, date_naissance, lieu_naissance, 
                     email_etudiant, telephone_etudiant, niveau_id, specialite_id) 
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    matricule, nni, nom, prenom, date_naissance, lieu_naissance,
                    email_etudiant, telephone_etudiant, niveau_id, None  # specialite_id is optional
                ))
                
                successful_imports += 1
                
            except Exception as e:
                errors.append(f"Row {index + 2}: Database error - {str(e)}")
                continue
        
        # Commit all successful insertions
        if successful_imports > 0:
            mysql.connection.commit()
        
        cur.close()
        
        # Prepare response
        if successful_imports > 0 and not errors:
            return jsonify({
                'success': True,
                'message': f'Successfully imported {successful_imports} students!'
            })
        elif successful_imports > 0 and errors:
            return jsonify({
                'success': True,
                'message': f'Imported {successful_imports} students with {len(errors)} errors',
                'errors': errors[:10],  # Limit error messages to avoid huge responses
                'total_errors': len(errors)
            })
        else:
            return jsonify({
                'success': False,
                'message': 'No students were imported',
                'errors': errors[:10],
                'total_errors': len(errors)
            })
            
    except Exception as e:
        # Rollback in case of any major error
        try:
            mysql.connection.rollback()
        except:
            pass
        return jsonify({
            'success': False,
            'message': f'Unexpected error: {str(e)}'
        })
    
@admin_bp.route("/etudiants/edit/<int:etudiant_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_etudiant(etudiant_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM etudiant WHERE id = %s", (etudiant_id,))
    etudiant = cur.fetchone()
    cur.execute("SELECT id, name FROM specialite ORDER BY name")
    specialites = cur.fetchall()
    cur.execute("SELECT n.id, n.nom_niveau, ans.annee FROM niveau n JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY n.nom_niveau")
    niveaux = cur.fetchall()
    cur.close()

    if not etudiant:
        flash("Student not found.", "danger")
        return redirect(url_for("admin.manage_etudiants"))

    if request.method == "POST":
        matricule = request.form.get("matricule")
        nom = request.form.get("nom")
        prenom = request.form.get("prenom")
        date_naissance = request.form.get("date_naissance")
        lieu_naissance = request.form.get("lieu_naissance")
        email_etudiant = request.form.get("email_etudiant")
        telephone_etudiant = request.form.get("telephone_etudiant")
        specialite_id = request.form.get("specialite_id")
        niveau_id = request.form.get("niveau_id")

        if not all([matricule, nom, prenom, date_naissance, specialite_id, niveau_id]):
            flash("Matricule, name, surname, birth date, speciality, and level are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE etudiant SET matricule=%s, nom=%s, prenom=%s, date_naissance=%s, lieu_naissance=%s, email_etudiant=%s, telephone_etudiant=%s, specialite_id=%s, niveau_id=%s WHERE id=%s",
                            (matricule, nom, prenom, date_naissance, lieu_naissance, email_etudiant, telephone_etudiant, specialite_id, niveau_id, etudiant_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Student {prenom} {nom} updated successfully!", "success")
                return redirect(url_for("admin.manage_etudiants"))
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating student: {str(e)}", "danger")
    return render_template("edit_etudiant.html", etudiant=etudiant, specialites=specialites, niveaux=niveaux)

@admin_bp.route("/etudiants/delete/<int:etudiant_id>", methods=["POST"])
@login_required
@admin_required
def delete_etudiant(etudiant_id):
    try:
        cur = mysql.connection.cursor()
        # Check dependencies: resultat
        cur.execute("SELECT COUNT(*) as count FROM resultat WHERE etudiant_id = %s", (etudiant_id,))
        dependency = cur.fetchone()
        if dependency and dependency["count"] > 0:
            flash("Cannot delete student as they have associated results. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM etudiant WHERE id = %s", (etudiant_id,))
            mysql.connection.commit()
            flash("Student deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting student: {str(e)}", "danger")
    return redirect(url_for("admin.manage_etudiants"))

# --- Resultat Type Management ---
@admin_bp.route("/resultat_types")
@login_required
@admin_required
def manage_resultat_types():
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nom_type, ponderation FROM resultat_type ORDER BY nom_type")
    resultat_types = cur.fetchall()
    
    cur.close()
    return render_template("manage_resultat_types.html", resultat_types=resultat_types)

@admin_bp.route("/resultat_types/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_resultat_type():
    if request.method == "POST":
        nom_type = request.form.get("nom_type")
        ponderation = request.form.get("ponderation")
        if not nom_type or not ponderation:
            flash("Result type name and ponderation are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO resultat_type (nom_type, ponderation) VALUES (%s, %s)", (nom_type, float(ponderation)))
                mysql.connection.commit()
                cur.close()
                flash(f"Result type {nom_type} created successfully!", "success")
                return redirect(url_for("admin.manage_resultat_types"))
            except ValueError:
                 flash("Ponderation must be a valid number.", "danger")
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating result type: {str(e)}", "danger")
    return render_template("create_resultat_type.html")

@admin_bp.route("/resultat_types/edit/<int:type_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_resultat_type(type_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nom_type, ponderation FROM resultat_type WHERE id = %s", (type_id,))
    resultat_type = cur.fetchone()
    cur.close()

    if not resultat_type:
        flash("Result type not found.", "danger")
        return redirect(url_for("admin.manage_resultat_types"))

    if request.method == "POST":
        nom_type = request.form.get("nom_type")
        ponderation = request.form.get("ponderation")
        if not nom_type or not ponderation:
            flash("Result type name and ponderation are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE resultat_type SET nom_type=%s, ponderation=%s WHERE id=%s", (nom_type, float(ponderation), type_id))
                mysql.connection.commit()
                cur.close()
                flash(f"Result type {nom_type} updated successfully!", "success")
                return redirect(url_for("admin.manage_resultat_types"))
            except ValueError:
                 flash("Ponderation must be a valid number.", "danger")
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating result type: {str(e)}", "danger")
    return render_template("edit_resultat_type.html", resultat_type=resultat_type)

@admin_bp.route("/resultat_types/delete/<int:type_id>", methods=["POST"])
@login_required
@admin_required
def delete_resultat_type(type_id):
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT COUNT(*) as count FROM resultat WHERE resultat_type_id = %s", (type_id,))
        dependency = cur.fetchone()
        if dependency and dependency["count"] > 0:
            flash("Cannot delete result type as it has associated results. Delete them first.", "danger")
        else:
            cur.execute("DELETE FROM resultat_type WHERE id = %s", (type_id,))
            mysql.connection.commit()
            flash("Result type deleted successfully!", "success")
        cur.close()
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting result type: {str(e)}", "danger")
    return redirect(url_for("admin.manage_resultat_types"))

# --- Resultat Management (Admin view) ---
@admin_bp.route("/resultats")
@login_required
@admin_required
def manage_resultats(): # Admin can view all results
    cur = mysql.connection.cursor()
    # A more comprehensive query for admin to view results
    cur.execute("""
        SELECT r.id, e.matricule, e.nom AS etudiant_nom, e.prenom AS etudiant_prenom, 
               m.nom_matiere, rt.nom_type, r.note, r.date_enregistrement,
               ans.annee AS annee_scolaire, niv.nom_niveau, spe.name AS specialite_nom
        FROM resultat r
        JOIN etudiant e ON r.etudiant_id = e.id
        JOIN matiere m ON r.matiere_id = m.id
        JOIN resultat_type rt ON r.resultat_type_id = rt.id
        JOIN niveau niv ON e.niveau_id = niv.id
        JOIN annee_scolaire ans ON niv.annee_scolaire_id = ans.id
        JOIN specialite spe ON e.specialite_id = spe.id
        ORDER BY ans.annee DESC, spe.name, niv.nom_niveau, e.nom, e.prenom, m.nom_matiere, rt.nom_type
    """)
    resultats = cur.fetchall()
    cur.close()
    return render_template("manage_resultats.html", resultats=resultats)

@admin_bp.route("/resultats/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_resultat(): # Admin can create any result
    cur = mysql.connection.cursor()
    cur.execute("SELECT e.id, e.matricule, e.nom, e.prenom FROM etudiant e JOIN niveau n ON e.niveau_id = n.id JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY e.nom, e.prenom")
    etudiants = cur.fetchall()
    cur.execute("SELECT m.id, m.nom_matiere, m.code_matiere FROM matiere m JOIN niveau n ON m.niveau_id = n.id JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY m.nom_matiere")
    matieres = cur.fetchall()
    cur.execute("SELECT id, nom_type FROM resultat_type ORDER BY nom_type")
    resultat_types = cur.fetchall()
    cur.close()

    if request.method == "POST":
        etudiant_id = request.form.get("etudiant_id")
        matiere_id = request.form.get("matiere_id")
        resultat_type_id = request.form.get("resultat_type_id")
        note = request.form.get("note")

        if not all([etudiant_id, matiere_id, resultat_type_id, note]):
            flash("All fields are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("INSERT INTO resultat (etudiant_id, matiere_id, resultat_type_id, note) VALUES (%s, %s, %s, %s)",
                            (etudiant_id, matiere_id, resultat_type_id, float(note)))
                mysql.connection.commit()
                cur.close()
                flash("Result created successfully!", "success")
                return redirect(url_for("admin.manage_resultats"))
            except ValueError:
                flash("Note must be a valid number.", "danger")
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error creating result: {str(e)}", "danger")
    return render_template("create_resultat.html", etudiants=etudiants, matieres=matieres, resultat_types=resultat_types)

@admin_bp.route("/resultats/edit/<int:resultat_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_resultat(resultat_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM resultat WHERE id = %s", (resultat_id,))
    resultat = cur.fetchone()
    cur.execute("SELECT e.id, e.matricule, e.nom, e.prenom FROM etudiant e JOIN niveau n ON e.niveau_id = n.id JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY e.nom, e.prenom")
    etudiants = cur.fetchall()
    cur.execute("SELECT m.id, m.nom_matiere, m.code_matiere FROM matiere m JOIN niveau n ON m.niveau_id = n.id JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id WHERE ans.current = TRUE ORDER BY m.nom_matiere")
    matieres = cur.fetchall()
    cur.execute("SELECT id, nom_type FROM resultat_type ORDER BY nom_type")
    resultat_types = cur.fetchall()
    cur.close()

    if not resultat:
        flash("Result not found.", "danger")
        return redirect(url_for("admin.manage_resultats"))

    if request.method == "POST":
        etudiant_id = request.form.get("etudiant_id")
        matiere_id = request.form.get("matiere_id")
        resultat_type_id = request.form.get("resultat_type_id")
        note = request.form.get("note")

        if not all([etudiant_id, matiere_id, resultat_type_id, note]):
            flash("All fields are required.", "danger")
        else:
            try:
                cur = mysql.connection.cursor()
                cur.execute("UPDATE resultat SET etudiant_id=%s, matiere_id=%s, resultat_type_id=%s, note=%s WHERE id=%s",
                            (etudiant_id, matiere_id, resultat_type_id, float(note), resultat_id))
                mysql.connection.commit()
                cur.close()
                flash("Result updated successfully!", "success")
                return redirect(url_for("admin.manage_resultats"))
            except ValueError:
                flash("Note must be a valid number.", "danger")
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error updating result: {str(e)}", "danger")
    return render_template("edit_resultat.html", resultat=resultat, etudiants=etudiants, matieres=matieres, resultat_types=resultat_types)

@admin_bp.route("/resultats/delete/<int:resultat_id>", methods=["POST"])
@login_required
@admin_required
def delete_resultat(resultat_id):
    try:
        cur = mysql.connection.cursor()
        cur.execute("DELETE FROM resultat WHERE id = %s", (resultat_id,))
        mysql.connection.commit()
        cur.close()
        flash("Result deleted successfully!", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error deleting result: {str(e)}", "danger")
    return redirect(url_for("admin.manage_resultats"))

