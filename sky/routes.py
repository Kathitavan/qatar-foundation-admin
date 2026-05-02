import secrets
from datetime import datetime, timedelta

from flask import Blueprint, request, jsonify, render_template, redirect, url_for, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, Admin, Opportunity

# ─────────────────────────────────────────────
# Blueprint setup
# ─────────────────────────────────────────────
main = Blueprint('main', __name__)

# In-memory token store  { token: (admin_id, expiry_datetime) }
# For production use Redis or a DB table instead.
password_reset_tokens = {}


# ─────────────────────────────────────────────
# HTML Page Routes  (serve the UI files)
# ─────────────────────────────────────────────

@main.route('/')
def index():
    """Landing / signup page."""
    return render_template('admin.html')


@main.route('/login')
def login_page():
    """Login page."""
    return render_template('admin.html')


@main.route('/dashboard')
@login_required
def dashboard():
    """Dashboard — only for logged-in admins."""
    return render_template('admin.html')


# ─────────────────────────────────────────────
# Task 1  ·  Authentication API Routes
# ─────────────────────────────────────────────

# US-1.1  Admin Sign Up
@main.route('/api/signup', methods=['POST'])
def signup():
    data = request.get_json()

    full_name        = (data.get('full_name') or '').strip()
    email            = (data.get('email') or '').strip().lower()
    password         = data.get('password') or ''
    confirm_password = data.get('confirm_password') or ''

    # --- Validation ---
    if not all([full_name, email, password, confirm_password]):
        return jsonify({'error': 'All fields are required.'}), 400

    if '@' not in email or '.' not in email.split('@')[-1]:
        return jsonify({'error': 'Please enter a valid email address.'}), 400

    if len(password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters.'}), 400

    if password != confirm_password:
        return jsonify({'error': 'Passwords do not match.'}), 400

    # --- Check duplicate email ---
    if Admin.query.filter_by(email=email).first():
        return jsonify({'error': 'An account with this email already exists.'}), 409

    # --- Save new admin (NEVER store plain-text password) ---
    hashed_pw = generate_password_hash(password, method='pbkdf2:sha256')
    new_admin = Admin(full_name=full_name, email=email, password_hash=hashed_pw)
    db.session.add(new_admin)
    db.session.commit()

    return jsonify({'message': 'Account created successfully. Please log in.'}), 201


# US-1.2  Admin Login
@main.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()

    email       = (data.get('email') or '').strip().lower()
    password    = data.get('password') or ''
    remember_me = bool(data.get('remember_me', False))

    admin = Admin.query.filter_by(email=email).first()

    # Generic error — never reveal which field is wrong (US-1.2 security requirement)
    if not admin or not check_password_hash(admin.password_hash, password):
        return jsonify({'error': 'Invalid email or password.'}), 401

    login_user(admin, remember=remember_me)

    return jsonify({
        'message': 'Login successful.',
        'redirect': '/dashboard',
        'admin': admin.to_dict()
    }), 200


# Admin Logout
@main.route('/api/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return jsonify({'message': 'Logged out successfully.', 'redirect': '/login'}), 200


# US-1.3  Forgot Password
@main.route('/api/forgot-password', methods=['POST'])
def forgot_password():
    data  = request.get_json()
    email = (data.get('email') or '').strip().lower()

    # Always return success — prevents email enumeration (US-1.3 security requirement)
    admin = Admin.query.filter_by(email=email).first()

    if admin:
        token  = secrets.token_urlsafe(32)
        expiry = datetime.utcnow() + timedelta(hours=1)
        password_reset_tokens[token] = (admin.id, expiry)

        reset_link = f"http://localhost:5000/reset-password/{token}"
        # Print to console — no real email needed at this stage
        print(f"\n[PASSWORD RESET LINK for {email}]\n  {reset_link}\n  Expires at: {expiry} UTC\n")

    return jsonify({
        'message': 'If that email is registered, a reset link has been sent.'
    }), 200


# US-1.3  Reset Password (use the token from the link)
@main.route('/api/reset-password/<token>', methods=['POST'])
def reset_password(token):
    entry = password_reset_tokens.get(token)

    if not entry:
        return jsonify({'error': 'Invalid or expired reset link.'}), 400

    admin_id, expiry = entry

    if datetime.utcnow() > expiry:
        del password_reset_tokens[token]
        return jsonify({'error': 'This reset link has expired. Please request a new one.'}), 400

    data         = request.get_json()
    new_password = data.get('password') or ''

    if len(new_password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters.'}), 400

    admin = Admin.query.get(admin_id)
    if not admin:
        return jsonify({'error': 'Admin account not found.'}), 404

    admin.password_hash = generate_password_hash(new_password, method='pbkdf2:sha256')
    db.session.commit()
    del password_reset_tokens[token]  # single-use token

    return jsonify({'message': 'Password reset successfully. Please log in.'}), 200


# Reset password page (serves UI for the token link)
@main.route('/reset-password/<token>')
def reset_password_page(token):
    return render_template('admin.html')   # Single page serves all UI


# ─────────────────────────────────────────────
# Task 2  ·  Opportunity Management API Routes
# (All return JSON — no page refreshes)
# ─────────────────────────────────────────────

# US-2.1  View All Opportunities  (GET)
@main.route('/api/opportunities', methods=['GET'])
@login_required
def get_opportunities():
    """Return all opportunities that belong to the current admin."""
    ops = Opportunity.query.filter_by(admin_id=current_user.id).all()
    return jsonify({'status': 'success', 'data': [op.to_dict() for op in ops]}), 200


# US-2.2  Add a New Opportunity  (POST)
@main.route('/api/opportunities', methods=['POST'])
@login_required
def create_opportunity():
    data = request.get_json()

    # --- Required fields ---
    name                 = (data.get('name') or '').strip()
    duration             = (data.get('duration') or '').strip()
    start_date           = (data.get('start_date') or '').strip()
    description          = (data.get('description') or '').strip()
    skills               = (data.get('skills') or '').strip()
    category             = (data.get('category') or '').strip()
    future_opportunities = (data.get('future_opportunities') or '').strip()
    max_applicants       = data.get('max_applicants')   # optional

    if not all([name, duration, start_date, description, skills, category, future_opportunities]):
        return jsonify({'error': 'All required fields must be filled.'}), 400

    if category not in Opportunity.ALLOWED_CATEGORIES:
        return jsonify({
            'error': f"Invalid category. Choose from: {', '.join(Opportunity.ALLOWED_CATEGORIES)}"
        }), 400

    # max_applicants is optional; cast to int only if provided
    if max_applicants is not None and max_applicants != '':
        try:
            max_applicants = int(max_applicants)
        except (ValueError, TypeError):
            return jsonify({'error': 'Max applicants must be a number.'}), 400
    else:
        max_applicants = None

    op = Opportunity(
        name=name,
        duration=duration,
        start_date=start_date,
        description=description,
        skills=skills,
        category=category,
        future_opportunities=future_opportunities,
        max_applicants=max_applicants,
        admin_id=current_user.id
    )
    db.session.add(op)
    db.session.commit()

    return jsonify({'status': 'success', 'data': op.to_dict()}), 201


# US-2.4  View Opportunity Details  (GET single)
@main.route('/api/opportunities/<int:op_id>', methods=['GET'])
@login_required
def get_opportunity(op_id):
    op = Opportunity.query.get_or_404(op_id)

    if op.admin_id != current_user.id:
        return jsonify({'error': 'Access denied.'}), 403

    return jsonify({'status': 'success', 'data': op.to_dict()}), 200


# US-2.5  Edit an Opportunity  (PUT)
@main.route('/api/opportunities/<int:op_id>', methods=['PUT'])
@login_required
def update_opportunity(op_id):
    op = Opportunity.query.get_or_404(op_id)

    if op.admin_id != current_user.id:
        return jsonify({'error': 'Access denied.'}), 403

    data = request.get_json()

    name                 = (data.get('name') or '').strip()
    duration             = (data.get('duration') or '').strip()
    start_date           = (data.get('start_date') or '').strip()
    description          = (data.get('description') or '').strip()
    skills               = (data.get('skills') or '').strip()
    category             = (data.get('category') or '').strip()
    future_opportunities = (data.get('future_opportunities') or '').strip()
    max_applicants       = data.get('max_applicants')

    if not all([name, duration, start_date, description, skills, category, future_opportunities]):
        return jsonify({'error': 'All required fields must be filled.'}), 400

    if category not in Opportunity.ALLOWED_CATEGORIES:
        return jsonify({
            'error': f"Invalid category. Choose from: {', '.join(Opportunity.ALLOWED_CATEGORIES)}"
        }), 400

    if max_applicants is not None and max_applicants != '':
        try:
            max_applicants = int(max_applicants)
        except (ValueError, TypeError):
            return jsonify({'error': 'Max applicants must be a number.'}), 400
    else:
        max_applicants = None

    op.name                 = name
    op.duration             = duration
    op.start_date           = start_date
    op.description          = description
    op.skills               = skills
    op.category             = category
    op.future_opportunities = future_opportunities
    op.max_applicants       = max_applicants

    db.session.commit()
    return jsonify({'status': 'success', 'data': op.to_dict()}), 200


# US-2.6  Delete an Opportunity  (DELETE)
@main.route('/api/opportunities/<int:op_id>', methods=['DELETE'])
@login_required
def delete_opportunity(op_id):
    op = Opportunity.query.get_or_404(op_id)

    if op.admin_id != current_user.id:
        return jsonify({'error': 'Access denied.'}), 403

    db.session.delete(op)
    db.session.commit()
    return jsonify({'status': 'success', 'message': 'Opportunity deleted successfully.'}), 200


# ─────────────────────────────────────────────
# Utility: current logged-in user info
# ─────────────────────────────────────────────
@main.route('/api/me', methods=['GET'])
@login_required
def me():
    return jsonify({'status': 'success', 'data': current_user.to_dict()}), 200
