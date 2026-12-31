import os
import sys

# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Import the app instance from src/__init__.py
from src import app

if __name__ == '__main__':
    # Ensure template and static folders (and subfolders) exist, 
    # as they are expected by Flask app defined in src/__init__.py
    # The paths are relative to src/ where __init__.py (and thus app) is defined.
    project_root = os.path.dirname(os.path.dirname(__file__)) # result_management_app
    src_dir = os.path.join(project_root, "src")
    template_dir = os.path.join(src_dir, "templates") # app.template_folder is src/templates
    static_dir = os.path.join(src_dir, "static")       # app.static_folder is src/static
    
    if not os.path.exists(template_dir):
        os.makedirs(template_dir)
    if not os.path.exists(static_dir):
        os.makedirs(static_dir)
        
    sub_template_dirs = ["admin", "auth", "professor", "student"]
    for sub_dir in sub_template_dirs:
        path_to_create = os.path.join(template_dir, sub_dir)
        if not os.path.exists(path_to_create):
            os.makedirs(path_to_create)
    app.run(host="0.0.0.0", port=5000, debug=False)
