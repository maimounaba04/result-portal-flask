from flask import Blueprint, render_template, request, flash, redirect, url_for, session
import os
import sys
from datetime import datetime

# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import mysql instance from src/__init__.py for Flask-MySQLdb
from src import mysql

student_bp = Blueprint("student", __name__, template_folder="../templates/student", static_folder="../static")

@student_bp.route("/")
@student_bp.route("/search", methods=["GET", "POST"])
def search_results_home():
    if request.method == "POST":
        matricule = request.form.get("matricule")
        nni = request.form.get("nni")
        phone_number = request.form.get("phone_number")
        access_code = request.form.get("access_code")

        # Validate required fields
        if not matricule or not nni or not access_code:
            flash("Matricule, NNI, and Access Code are required to search for results.", "warning")
            return render_template("search_home.html")

        try:
            cur = mysql.connection.cursor()
            # First, verify student identity using matricule and NNI
            student_query = "SELECT id, matricule, nom, prenom, email_etudiant, nni, telephone_etudiant FROM etudiant WHERE matricule = %s AND nni = %s"
            params = [matricule, nni]
            
            # Add phone number to query if provided
            if phone_number:
                student_query += " AND telephone_etudiant = %s"
                params.append(phone_number)
                
            cur.execute(student_query, tuple(params))
            student_info = cur.fetchone()

            if not student_info:
                cur.close()
                flash("Student not found with the provided credentials. Please check and try again.", "danger")
                return render_template("search_home.html")
            
            student_id = student_info["id"]
            
            # Validate access code - check if there's a valid non-expired code for this student
            cur.execute("""
                SELECT sac.id, sac.resultat_id, sac.access_code, sac.is_used, sac.expires_at 
                FROM student_access_codes sac
                WHERE sac.student_id = %s AND sac.access_code = %s AND sac.is_used = 0
                AND (sac.expires_at IS NULL OR sac.expires_at > NOW())
                ORDER BY sac.created_at DESC
                LIMIT 1
            """, (student_id, access_code))
            
            code_info = cur.fetchone()
            
            if not code_info:
                cur.close()
                flash("Invalid or expired access code. Please check your email for the latest code or contact administration.", "danger")
                return render_template("search_home.html")
            
            # If we reach here, the access code is valid
            # Mark the code as used
            cur.execute("UPDATE student_access_codes SET is_used = 0 WHERE id = %s", (code_info["id"],))
            mysql.connection.commit()
            
            # Get the results
            query_results = """
                SELECT 
                    r.id as resultat_id,
                    r.note,
                    r.observation,
                    r.viewed,
                    r.date_consultation,
                    r.date_enregistrement AS date_publication,
                    m.nom_matiere,
                    m.code_matiere,
                    sem.nom_semestre,
                    n.nom_niveau,
                    ans.annee AS annee_scolaire,
                    rt.nom_type AS type_resultat_nom,
                    p.nom AS prof_nom,
                    p.prenom AS prof_prenom
                FROM resultat r
                JOIN matiere m ON r.matiere_id = m.id
                JOIN resultat_type rt ON r.resultat_type_id = rt.id
                JOIN professeur p ON r.professeur_id = p.id
                JOIN etudiant e ON r.etudiant_id = e.id
                JOIN niveau n ON e.niveau_id = n.id
                JOIN semestre sem ON m.semestre_id = sem.id
                JOIN annee_scolaire ans ON n.annee_scolaire_id = ans.id
                WHERE r.etudiant_id = %s
                ORDER BY r.date_enregistrement DESC, ans.annee DESC, n.nom_niveau, sem.nom_semestre, m.nom_matiere
            """
            cur.execute(query_results, (student_id,))
            results = cur.fetchall()
            
            # Mark results as viewed
            if results:
                result_ids_to_update = [res["resultat_id"] for res in results if not res["viewed"]]
                if result_ids_to_update:
                    try:
                        placeholders = ",".join(["%s"] * len(result_ids_to_update))
                        update_query = f"UPDATE resultat SET viewed = TRUE, date_consultation = NOW() WHERE id IN ({placeholders})"
                        cur.execute(update_query, tuple(result_ids_to_update))
                        mysql.connection.commit()
                    except Exception as e_update:
                        mysql.connection.rollback()
                        flash(f"Error updating view status: {str(e_update)}", "warning")
            cur.close()
            return render_template("view_results.html", student=student_info, results=results)

        except Exception as e:
            if 'cur' in locals() and cur and not cur.closed:
                cur.close()
            flash(f"An error occurred while searching for results: {str(e)}", "danger")
            # Log the error for debugging
            print(f"Error in student search: {str(e)}")
            return render_template("search_home.html")

    return render_template("search_home.html")