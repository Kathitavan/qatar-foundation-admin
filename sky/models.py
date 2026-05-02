from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    """
    Admin user model — stores login credentials for Qatar Foundation admin users.
    
    Attributes:
        id: Primary key
        full_name: Admin's full name
        email: Unique email address
        password_hash: Hashed password (NEVER store plaintext)
        opportunities: One-to-many relationship to Opportunity records
    """
    __tablename__ = 'admin'

    id            = db.Column(db.Integer, primary_key=True)
    full_name     = db.Column(db.String(100), nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    # One admin → many opportunities (cascade delete when admin is deleted)
    opportunities = db.relationship('Opportunity', backref='creator', lazy=True,
                                    cascade='all, delete-orphan')

    def to_dict(self):
        """Return admin info as a dictionary (excluding sensitive data)."""
        return {
            'id': self.id,
            'full_name': self.full_name,
            'email': self.email
        }


class Opportunity(db.Model):
    """
    Opportunity model — stores opportunity details posted by admins.
    
    Attributes:
        id: Primary key
        name: Opportunity title
        duration: Expected duration (e.g., "3 months")
        start_date: When the opportunity starts
        description: Detailed description
        skills: Required skills (comma-separated)
        category: Category (must be in ALLOWED_CATEGORIES)
        future_opportunities: Description of future opportunities
        max_applicants: Optional cap on number of applicants
        admin_id: Foreign key to Admin (who posted this opportunity)
        created_at: Timestamp when created
    """
    __tablename__ = 'opportunity'

    id                    = db.Column(db.Integer, primary_key=True)
    name                  = db.Column(db.String(150), nullable=False)
    duration              = db.Column(db.String(100), nullable=False)
    start_date            = db.Column(db.String(50), nullable=False)
    description           = db.Column(db.Text, nullable=False)
    skills                = db.Column(db.Text, nullable=False)  # comma-separated
    category              = db.Column(db.String(50), nullable=False)
    future_opportunities  = db.Column(db.Text, nullable=False)
    max_applicants        = db.Column(db.Integer, nullable=True)  # optional
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)

    # Foreign key → Admin who created this opportunity
    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=False)

    # Allowed categories for validation
    ALLOWED_CATEGORIES = ['Technology', 'Business', 'Design',
                          'Marketing', 'Data Science', 'Other']

    def to_dict(self):
        """Return opportunity data as a dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'duration': self.duration,
            'start_date': self.start_date,
            'description': self.description,
            'skills': self.skills,
            'category': self.category,
            'future_opportunities': self.future_opportunities,
            'max_applicants': self.max_applicants,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'admin_id': self.admin_id
        }
