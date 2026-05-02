import os
from flask import Flask, jsonify, request, redirect, url_for
from flask_login import LoginManager

from config import Config
from models import db, Admin
from routes import main


def create_app():
    # ── Set working directory to sky/ folder ──────
    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    # ── Initialize Flask with proper template/static folders ──
    # Look for templates and static files in the current directory (sky/)
    # instead of subdirectories, since we only have admin.html here
    app = Flask(
        __name__,
        template_folder='.',      # Templates are in sky/ directory
        static_folder='.',        # Static files (CSS, JS) are in sky/ directory
        static_url_path=''        # Serve static files from root (e.g., /admin.css not /static/admin.css)
    )
    app.config.from_object(Config)

    # ── Initialize extensions ──────────────────────
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'main.login_page'   # redirect here if @login_required fails

    @login_manager.user_loader
    def load_user(user_id):
        return Admin.query.get(int(user_id))

    # Handle AJAX 401 responses (instead of HTML redirect)
    @login_manager.unauthorized_handler
    def unauthorized():
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Authentication required. Please log in.'}), 401
        return redirect(url_for('main.login_page'))

    # ── Register blueprint ─────────────────────────
    app.register_blueprint(main)

    # ── Create tables on first run ─────────────────
    with app.app_context():
        db.create_all()
        print("✅ Database tables created (or already exist).")

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='localhost', port=5000)
