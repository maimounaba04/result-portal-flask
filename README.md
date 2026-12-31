# Portail de gestion des résultats scolaires

Application web en **Flask** pour gérer et publier les résultats des étudiants d'un établissement.

## Fonctionnalités

- **Espace administrateur** : gestion des étudiants, professeurs, utilisateurs, spécialités, niveaux, matières, semestres et années scolaires, types de résultats et résultats.
- **Espace professeur** : consultation de ses matières, saisie et modification des notes, import de résultats.
- **Espace étudiant** : recherche et consultation de ses résultats.
- **Notifications par e-mail** lors de la publication des résultats (Flask-Mail).
- **Interface multilingue** français / arabe (Flask-Babel).
- Authentification avec gestion des rôles.

## Technologies

Python, Flask, MySQL (Flask-MySQLdb), Flask-Mail, Flask-Babel, HTML/CSS, JavaScript.

## Lancer le projet

```bash
pip install -r requirements.txt
cp .env.example .env   # puis renseigner les accès MySQL et e-mail
python src/main.py
```

L'application est disponible sur http://localhost:5000.
