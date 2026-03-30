from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Invoice(db.Model):
    __tablename__ = 'invoices'

    id             = db.Column(db.Integer, primary_key=True)
    company_name   = db.Column(db.String(255), nullable=False)
    invoice_number = db.Column(db.String(100), unique=True, nullable=False)
    order_number   = db.Column(db.String(100))
    account_number = db.Column(db.String(100))
    date_created   = db.Column(db.Date)
    due_date       = db.Column(db.Date)
    amount_due     = db.Column(db.Float, default=0.0)
    balance        = db.Column(db.Float, default=0.0)
    pdf_filename   = db.Column(db.String(255))
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    payments = db.relationship('Payment', backref='invoice', lazy=True, cascade='all, delete-orphan')

    @property
    def is_overdue(self):
        if self.due_date and self.balance > 0:
            return self.due_date < datetime.utcnow().date()
        return False

    @property
    def status(self):
        if self.balance <= 0:
            return 'paid'
        if self.is_overdue:
            return 'overdue'
        return 'open'


class Payment(db.Model):
    __tablename__ = 'payments'

    id         = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    amount     = db.Column(db.Float, nullable=False)
    note       = db.Column(db.String(255))
    paid_on    = db.Column(db.Date, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
