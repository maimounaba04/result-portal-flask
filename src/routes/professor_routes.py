from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import functools
import os
import sys
import random
import string
from datetime import datetime, timedelta

from src import app
# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import mysql instance and mail from src/__init__.py for Flask-MySQLdb
from src import mysql, mail
from flask_mail import Message # Import Message for sending emails

# Re-use login_required decorator from admin_routes or define one here
# Assuming admin_routes.login_required is accessible and suitable.
from src.routes.admin_routes import login_required 

professor_bp = Blueprint("professor", __name__, template_folder="../templates/professor", static_folder="../static")

# --- Helper function to generate random access code ---
def generate_access_code(length=8):
    """Generate a random alphanumeric code of specified length"""
    characters = string.ascii_uppercase + string.digits
    # Remove potentially confusing characters like O, 0, I, 1
    characters = characters.replace('O', '').replace('0', '').replace('I', '').replace('1', '')
    return ''.join(random.choice(characters) for _ in range(length))

# --- Decorator for professor access ---
# --- Decorator for professor access ---
def professor_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if not session.get("user_id"):
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        # Fix: Use AND instead of OR - only deny if user is NOT staff AND also NOT superuser
        if not session.get("is_staff") and not session.get("is_superuser"):
            flash("You do not have permission to access this page.", "danger")
            return redirect(url_for("auth.login"))
        return view(**kwargs)
    return wrapped_view
@professor_bp.route("/dashboard")
@login_required
@professor_required
def professor_dashboard():
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT id, nom, prenom FROM professeur WHERE user_id = %s", (user_id,))
        professor_profile = cur.fetchone()
        cur.close()

        if not professor_profile:
            flash("Professor profile not found. Please contact an administrator.", "warning")
            return redirect(url_for("auth.logout"))

        return render_template("professor_dashboard.html", professor=professor_profile)
    except Exception as e:
        flash(f"Error loading dashboard: {str(e)}", "danger")
        return redirect(url_for("auth.login")) # Or a generic error page

@professor_bp.route("/my_subjects")
@login_required
@professor_required
def my_subjects():
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT id FROM professeur WHERE user_id = %s", (user_id,))
        prof = cur.fetchone()
        if not prof:
            cur.close()
            flash("Professor profile not found.", "danger")
            return redirect(url_for("professor.professor_dashboard"))
        
        professeur_id = prof["id"]
        # Corrected JOIN condition for semestre and niveau if matiere links to semestre directly
        # Assuming matiere has niveau_id and semestre_id as per previous admin_routes context
        cur.execute("""
            SELECT m.id, m.nom_matiere, m.code_matiere, sem.nom_semestre, n.nom_niveau, ans.annee 
            FROM matiere m 
            JOIN professeur_matieres pm ON m.id = pm.matiere_id
            JOIN semestre sem ON m.semestre_id = sem.id
            JOIN niveau n ON m.niveau_id = n.id  -- Assuming matiere has niveau_id
            JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id
            WHERE pm.professeur_id = %s
            ORDER BY ans.annee DESC, n.nom_niveau, sem.nom_semestre, m.nom_matiere
        """, (professeur_id,))
        subjects = cur.fetchall()
        print(subjects)
        cur.close()
        return render_template("my_subjects.html", subjects=subjects)
    except Exception as e:
        flash(f"Error loading subjects: {str(e)}", "danger")
        return redirect(url_for("professor.professor_dashboard"))

# --- Result Upload Section ---

@professor_bp.route("/upload_results/<int:matiere_id>", methods=["GET", "POST"])
@login_required
@professor_required
def upload_results_for_subject(matiere_id):
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        # Fetch subject info and professor_id
        cur.execute("""SELECT p.id as professeur_id, m.nom_matiere, m.code_matiere, 
                            m.semestre_id, s.nom_semestre, n.nom_niveau, ans.annee, m.niveau_id 
                     FROM professeur p 
                     JOIN professeur_matieres pm ON p.id = pm.professeur_id 
                     JOIN matiere m ON pm.matiere_id = m.id
                     JOIN semestre s ON m.semestre_id = s.id
                     JOIN niveau n ON m.niveau_id = n.id
                     JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id
                     WHERE p.user_id = %s AND m.id = %s""", (user_id, matiere_id))
        subject_info = cur.fetchone()

        if not subject_info:
            cur.close()
            flash("Subject not found or you are not assigned to teach it.", "danger")
            return redirect(url_for("professor.my_subjects"))

        professeur_id = subject_info["professeur_id"]
        # niveau_id from matiere is used to find students of that level
        niveau_id_for_students = subject_info["niveau_id"]
        specialite_id_for_students = None # Assuming students are filtered by niveau primarily for a subject
        # If subject is tied to a specialite, that should also be part of subject_info and used in student query
        # For now, let's assume matiere.niveau_id is the primary filter for students.

        # Fetch students for the subject's level (and specialite if applicable)
        # This query assumes students are primarily filtered by the level of the subject.
        # If subjects are also specific to specialities, the query needs to include specialite_id.
        cur.execute("""SELECT e.id as etudiant_id, e.matricule, e.nom, e.prenom, e.email_etudiant 
                       FROM etudiant e 
                       WHERE e.niveau_id = %s 
                       ORDER BY e.nom, e.prenom""", (niveau_id_for_students,))
        students = cur.fetchall()

        cur.execute("SELECT id, nom_type FROM resultat_type ORDER BY nom_type")
        result_types = cur.fetchall()
        
        cur.close() # Close cursor after all initial reads

        if request.method == "POST":
            resultat_type_id = request.form.get("type_resultat_id")
            code_validity_days = int(request.form.get("code_validity_days", 7))  # Default 7 days validity
            send_notifications = "send_notifications" in request.form

            if not resultat_type_id:
                flash("Result type is required.", "danger")
            else:
                # Begin transaction for inserting results
                cur = mysql.connection.cursor()
                students_with_scores_and_email = []
                scores_added_count = 0
                try:
                    for student in students:
                        note_field = f"note_{student['etudiant_id']}" # Use etudiant_id for unique field name
                        observation_field = f"observation_{student['etudiant_id']}"
                        note_str = request.form.get(note_field)
                        observation = request.form.get(observation_field)

                        if note_str is not None and note_str.strip() != "":
                            try:
                                parsed_note = float(note_str)
                                # Insert into resultat table
                                cur.execute("""INSERT INTO resultat 
                                               (etudiant_id, matiere_id, resultat_type_id, note, observation, professeur_id, date_enregistrement) 
                                               VALUES (%s, %s, %s, %s, %s, %s, NOW())""",
                                            (student["etudiant_id"], matiere_id, resultat_type_id, parsed_note, observation, professeur_id))
                                
                                # Get the last inserted resultat ID
                                resultat_id = cur.lastrowid
                                
                                # Generate an access code for this student and result
                                access_code = generate_access_code(8)
                                # Set expiration date (e.g., 7 days from now)
                                expires_at = (datetime.now() + timedelta(days=code_validity_days)).strftime('%Y-%m-%d %H:%M:%S')
                                
                                # Insert access code into student_access_codes table
                                cur.execute("""INSERT INTO student_access_codes 
                                              (student_id, resultat_id, access_code, is_used, created_at, expires_at) 
                                              VALUES (%s, %s, %s, 0, NOW(), %s)""",
                                           (student["etudiant_id"], resultat_id, access_code, expires_at))
                                
                                if student.get("email_etudiant"):
                                    students_with_scores_and_email.append({
                                        "email": student["email_etudiant"],
                                        "nom": student["nom"],
                                        "prenom": student["prenom"],
                                        "matiere_name": subject_info["nom_matiere"],
                                        "note": parsed_note,
                                        "access_code": access_code,
                                        "expires_at": expires_at
                                    })
                                scores_added_count += 1
                            except ValueError:
                                flash(f"Invalid note format for student {student['matricule']}. Skipping.", "warning")
                    
                    if scores_added_count > 0:
                        mysql.connection.commit()
                        flash(f"Results published successfully for {scores_added_count} students!", "success")
                    
                        # DEBUG: Print key variables
                        print(f"=== EMAIL DEBUG INFO ===")
                        print(f"send_notifications: {send_notifications}")
                        print(f"send_notifications type: {type(send_notifications)}")
                        print(f"students_with_scores_and_email count: {len(students_with_scores_and_email)}")
                        print(f"students_with_scores_and_email content: {students_with_scores_and_email}")
                        
                        # Check if checkbox was actually checked
                        checkbox_value = request.form.get("send_notifications")
                        print(f"Checkbox raw value: {checkbox_value}")
                        print(f"'send_notifications' in request.form: {'send_notifications' in request.form}")
                        
                        # Debug each student's email status
                        for i, student in enumerate(students):
                            note_field = f"note_{student['etudiant_id']}"
                            note_str = request.form.get(note_field)
                            email = student.get("email_etudiant")
                            print(f"Student {i+1}: {student['nom']} {student['prenom']}")
                            print(f"  - Has note: {note_str is not None and note_str.strip() != ''}")
                            print(f"  - Email: {email}")
                            print(f"  - Email exists: {bool(email)}")
                        
                        print(f"=== END DEBUG INFO ===")
                        if send_notifications and students_with_scores_and_email:
                            email_sent_count = 0
                            email_failed_count = 0
                            
                            # Debug log to console
                            print(f"Attempting to send {len(students_with_scores_and_email)} email notifications")
                            
                            try:
                                # Check if mail configuration exists
                                if not app.config.get("MAIL_SERVER"):
                                    flash("Email server not configured. Check MAIL_SERVER in app configuration.", "danger")
                                    print("MAIL_SERVER missing in app configuration")
                                else:
                                    print(f"Using mail server: {app.config.get('MAIL_SERVER')}")
                                    
                                # Try getting the sender email to verify configuration
                                sender_email = None
                                try:
                                    sender_email = app.config.get("MAIL_DEFAULT_SENDER")
                                    if isinstance(sender_email, tuple):
                                        sender_email = sender_email[1]
                                    print(f"Using sender email: {sender_email}")
                                except Exception as e_sender:
                                    flash(f"Invalid sender email configuration: {str(e_sender)}", "danger")
                                    print(f"Sender email error: {str(e_sender)}")
                                    
                                # Verify template exists
                                template_path = "result_notification.html"
                                template_exists = False
                                try:
                                    # Test if template exists by rendering with dummy data
                                    test_render = render_template(
                                        template_path,
                                        student_name="Test",
                                        subject_name="Test",
                                        score=0,
                                        access_code="TEST",
                                        expiry_date="01 January 2023",
                                        portal_url="#",
                                        current_year=datetime.now().year
                                    )
                                    template_exists = True
                                    print(f"Template {template_path} exists and can be rendered")
                                except Exception as e_template:
                                    flash(f"Email template error: {str(e_template)}", "danger")
                                    print(f"Template error: {str(e_template)}")
                                    
                                # Only proceed if we have a valid sender and template
                                if sender_email and template_exists:
                                    with mail.connect() as conn:
                                        for student_data in students_with_scores_and_email:
                                            try:
                                                msg_title = f"New Result Published: {student_data['matiere_name']} - Access Code"
                                                
                                                # Create the email message
                                                msg = Message(msg_title, sender=sender_email, recipients=[student_data["email"]])
                                                
                                                # Format expiry date for display
                                                expiry_date = datetime.strptime(student_data["expires_at"], '%Y-%m-%d %H:%M:%S').strftime('%d %B %Y')
                                                
                                                # Get the current year for copyright notice
                                                current_year = datetime.now().year
                                                
                                                # Assuming your student portal URL - make this absolute
                                                portal_url = url_for('student.search_results_home', _external=True)
                                                
                                                # Create the student's full name
                                                student_name = f"{student_data['prenom']} {student_data['nom']}"
                                                
                                                # Plain text version (as fallback)
                                                msg.body = f"""Dear {student_name},
                        
                        A new result for the subject {student_data["matiere_name"]} has been published.
                        Your score is: {student_data["note"]}
                        
                        To view your results, you need to enter the following access code along with your Matricule and NNI: {student_data["access_code"]}
                        
                        This code is valid until {expiry_date} and can only be used once.
                        
                        You can view your results by visiting the student portal.
                        
                        Regards,
                        Result Management System"""
                                                
                                                # HTML version with template
                                                msg.html = render_template(
                                                    template_path,
                                                    student_name=student_name,
                                                    subject_name=student_data["matiere_name"],
                                                    score=student_data["note"],
                                                    access_code=student_data["access_code"],
                                                    expiry_date=expiry_date,
                                                    portal_url=portal_url,
                                                    current_year=current_year
                                                )
                                                
                                                print(f"Sending email to {student_data['email']} for {student_name}")
                                                conn.send(msg)
                                                email_sent_count += 1
                                                print(f"Successfully sent email to {student_data['email']}")
                                            except Exception as e_mail:
                                                print(f"Failed to send email to {student_data['email']}: {str(e_mail)}")
                                                email_failed_count += 1
                            
                                    if email_sent_count > 0:
                                        flash(f"{email_sent_count} email notifications with access codes sent successfully.", "info")
                                    if email_failed_count > 0:
                                        flash(f"Failed to send {email_failed_count} email notifications. Please check server logs.", "warning")
                                else:
                                    flash("Email sending skipped due to configuration issues.", "warning")
                            except Exception as e_conn:
                                flash(f"Error connecting to mail server: {str(e_conn)}. Notifications not sent.", "danger")
                                print(f"Mail connection error: {str(e_conn)}")
                        elif not send_notifications:
                            print("❌ Email sending skipped: send_notifications is False")
                            flash("Email notifications were not requested.", "info")
                        elif not students_with_scores_and_email:
                            print("❌ Email sending skipped: No students with scores and email addresses")
                            flash("No students with email addresses found for notification.", "info")
                        else:
                            print("❌ Email sending skipped: Unknown reason")
                            flash("Email sending skipped for unknown reason.", "warning")
                    
                    else:
                        mysql.connection.rollback() 
                        flash("No scores were entered. Result publication cancelled.", "warning")
                    cur.close()
                    return redirect(url_for("professor.my_subjects"))

                except Exception as e_main:
                    mysql.connection.rollback()
                    flash(f"Error publishing results: {str(e_main)}", "danger")
                finally:
                    if cur:
                        cur.close()
        print(subject_info)
        return render_template("upload_results.html", subject_info=subject_info, students=students, result_types=result_types, matiere_id=matiere_id)

    except Exception as e_outer:
        flash(f"An error occurred: {str(e_outer)}", "danger")
        return redirect(url_for("professor.my_subjects"))

# Route to view results for a specific subject (for professor)
@professor_bp.route("/view_results/<int:matiere_id>")
@login_required
@professor_required
def view_results_for_subject(matiere_id):
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        # Verify professor is assigned to this matiere
        cur.execute("""SELECT m.id, m.nom_matiere, m.code_matiere 
                     FROM matiere m
                     JOIN professeur_matieres pm ON m.id = pm.matiere_id
                     JOIN professeur p ON pm.professeur_id = p.id
                     WHERE p.user_id = %s AND m.id = %s""", (user_id, matiere_id))
        subject_info = cur.fetchone()

        if not subject_info:
            cur.close()
            flash("Subject not found or you are not assigned to it.", "danger")
            return redirect(url_for("professor.my_subjects"))

        # Fetch results for this subject
        cur.execute("""SELECT e.matricule, e.nom, e.prenom, rt.nom_type, r.note, r.observation, r.date_enregistrement
                     FROM resultat r
                     JOIN etudiant e ON r.etudiant_id = e.id
                     JOIN resultat_type rt ON r.resultat_type_id = rt.id
                     WHERE r.matiere_id = %s AND r.professeur_id = (SELECT id FROM professeur WHERE user_id = %s)
                     ORDER BY e.nom, e.prenom, rt.nom_type""", (matiere_id, user_id))
        results = cur.fetchall()
        cur.close()
        return render_template("view_results.html", subject_info=subject_info, results=results)
    except Exception as e:
        flash(f"Error loading results: {str(e)}", "danger")
        return redirect(url_for("professor.my_subjects"))

# Route for professor to edit a specific student's score for a subject and result type
@professor_bp.route("/edit_student_score/<int:etudiant_id>/<int:matiere_id>/<int:resultat_type_id>", methods=["GET", "POST"])
@login_required
@professor_required
def edit_student_score(etudiant_id, matiere_id, resultat_type_id):
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        # Verify professor is assigned to this matiere
        cur.execute("""SELECT p.id as professeur_id, m.nom_matiere
                     FROM professeur p
                     JOIN professeur_matieres pm ON p.id = pm.professeur_id
                     JOIN matiere m ON pm.matiere_id = m.id
                     WHERE p.user_id = %s AND m.id = %s""", (user_id, matiere_id))
        prof_subject_check = cur.fetchone()
        if not prof_subject_check:
            cur.close()
            flash("You are not authorized to edit scores for this subject.", "danger")
            return redirect(url_for("professor.my_subjects"))
        
        professeur_id = prof_subject_check["professeur_id"]

        # Get student, subject, and result type details
        cur.execute("SELECT matricule, nom, prenom FROM etudiant WHERE id = %s", (etudiant_id,))
        student = cur.fetchone()
        cur.execute("SELECT nom_matiere FROM matiere WHERE id = %s", (matiere_id,))
        matiere = cur.fetchone()
        cur.execute("SELECT nom_type FROM resultat_type WHERE id = %s", (resultat_type_id,))
        resultat_type = cur.fetchone()

        # Get current score
        cur.execute("""SELECT note, observation FROM resultat 
                     WHERE etudiant_id = %s AND matiere_id = %s AND resultat_type_id = %s AND professeur_id = %s""",
                    (etudiant_id, matiere_id, resultat_type_id, professeur_id))
        current_result = cur.fetchone()
        cur.close()

        if not student or not matiere or not resultat_type:
            flash("Invalid student, subject, or result type specified.", "danger")
            return redirect(url_for("professor.view_results_for_subject", matiere_id=matiere_id))

        if request.method == "POST":
            new_note_str = request.form.get("note")
            new_observation = request.form.get("observation")
            if new_note_str is None or new_note_str.strip() == "":
                flash("Note cannot be empty.", "danger")
            else:
                try:
                    new_note = float(new_note_str)
                    cur = mysql.connection.cursor()
                    if current_result: # Update existing result
                        cur.execute("""UPDATE resultat SET note = %s, observation = %s, date_enregistrement = NOW() 
                                     WHERE etudiant_id = %s AND matiere_id = %s AND resultat_type_id = %s AND professeur_id = %s""",
                                    (new_note, new_observation, etudiant_id, matiere_id, resultat_type_id, professeur_id))
                    else: # Insert new result if it didn't exist (though UI flow might prevent this)
                        cur.execute("""INSERT INTO resultat (etudiant_id, matiere_id, resultat_type_id, note, observation, professeur_id, date_enregistrement) 
                                     VALUES (%s, %s, %s, %s, %s, %s, NOW())""",
                                    (etudiant_id, matiere_id, resultat_type_id, new_note, new_observation, professeur_id))
                    mysql.connection.commit()
                    cur.close()
                    flash("Score updated successfully!", "success")
                    return redirect(url_for("professor.view_results_for_subject", matiere_id=matiere_id))
                except ValueError:
                    flash("Invalid note format.", "danger")
                except Exception as e:
                    mysql.connection.rollback()
                    flash(f"Error updating score: {str(e)}", "danger")
                finally:
                    if cur:
                       cur.close()
        
        return render_template("edit_student_score.html", student=student, matiere=matiere, resultat_type=resultat_type, current_result=current_result, etudiant_id=etudiant_id, matiere_id=matiere_id, resultat_type_id=resultat_type_id)

    except Exception as e_outer:
        flash(f"An error occurred: {str(e_outer)}", "danger")
        return redirect(url_for("professor.my_subjects"))

# Route for professor to add a score if one doesn't exist (similar to edit, but for creation)
@professor_bp.route("/add_student_score/<int:etudiant_id>/<int:matiere_id>", methods=["GET", "POST"])
@login_required
@professor_required
def add_student_score(etudiant_id, matiere_id):
    user_id = session.get("user_id")
    try:
        cur = mysql.connection.cursor()
        cur.execute("""SELECT p.id as professeur_id, m.nom_matiere
                     FROM professeur p
                     JOIN professeur_matieres pm ON p.id = pm.professeur_id
                     JOIN matiere m ON pm.matiere_id = m.id
                     WHERE p.user_id = %s AND m.id = %s""", (user_id, matiere_id))
        prof_subject_check = cur.fetchone()
        if not prof_subject_check:
            cur.close()
            flash("You are not authorized to add scores for this subject.", "danger")
            return redirect(url_for("professor.my_subjects"))
        
        professeur_id = prof_subject_check["professeur_id"]

        cur.execute("SELECT matricule, nom, prenom FROM etudiant WHERE id = %s", (etudiant_id,))
        student = cur.fetchone()
        cur.execute("SELECT nom_matiere FROM matiere WHERE id = %s", (matiere_id,))
        matiere = cur.fetchone()
        cur.execute("SELECT id, nom_type FROM resultat_type ORDER BY nom_type")
        resultat_types = cur.fetchall()
        cur.close()

        if not student or not matiere:
            flash("Invalid student or subject specified.", "danger")
            return redirect(url_for("professor.view_results_for_subject", matiere_id=matiere_id))

        if request.method == "POST":
            resultat_type_id = request.form.get("resultat_type_id")
            note_str = request.form.get("note")
            observation = request.form.get("observation")

            if not resultat_type_id or not note_str or note_str.strip() == "":
                flash("Result type and note are required.", "danger")
            else:
                try:
                    note = float(note_str)
                    cur = mysql.connection.cursor()
                    # Check if a result already exists for this combination
                    cur.execute("""SELECT id FROM resultat 
                                 WHERE etudiant_id = %s AND matiere_id = %s AND resultat_type_id = %s AND professeur_id = %s""",
                                (etudiant_id, matiere_id, resultat_type_id, professeur_id))
                    existing_result = cur.fetchone()
                    if existing_result:
                        cur.close()
                        flash("A score for this student, subject, and result type already exists. Please edit it instead.", "warning")
                        return redirect(url_for("professor.edit_student_score", etudiant_id=etudiant_id, matiere_id=matiere_id, resultat_type_id=resultat_type_id))

                    cur.execute("""INSERT INTO resultat (etudiant_id, matiere_id, resultat_type_id, note, observation, professeur_id, date_enregistrement) 
                                 VALUES (%s, %s, %s, %s, %s, %s, NOW())""",
                                (etudiant_id, matiere_id, resultat_type_id, note, observation, professeur_id))
                    mysql.connection.commit()
                    cur.close()
                    flash("Score added successfully!", "success")
                    return redirect(url_for("professor.view_results_for_subject", matiere_id=matiere_id))
                except ValueError:
                    flash("Invalid note format.", "danger")
                except Exception as e:
                    mysql.connection.rollback()
                    flash(f"Error adding score: {str(e)}", "danger")
                finally:
                    if cur and not cur.closed:
                        cur.close()
        
        return render_template("add_student_score.html", student=student, matiere=matiere, resultat_types=resultat_types, etudiant_id=etudiant_id, matiere_id=matiere_id)

    except Exception as e_outer:
        flash(f"An error occurred: {str(e_outer)}", "danger")
        return redirect(url_for("professor.my_subjects"))

