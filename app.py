import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.utils import secure_filename
from models import db, Invoice, Payment
from extractor import extract_invoice_data
from datetime import datetime

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
ALLOWED_EXTENSIONS = {'pdf'}

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ar-directory-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ar_directory.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db.init_app(app)

with app.app_context():
    db.create_all()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ──────────────────────────────────────────────
# ROUTES
# ──────────────────────────────────────────────

@app.route('/')
def index():
    search = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '').strip()

    query = Invoice.query

    if search:
        like = f'%{search}%'
        query = query.filter(
            db.or_(
                Invoice.company_name.ilike(like),
                Invoice.invoice_number.ilike(like),
                Invoice.order_number.ilike(like),
                Invoice.account_number.ilike(like),
            )
        )

    invoices = query.order_by(Invoice.due_date.asc()).all()

    # Apply status filter in Python (uses @property)
    if status_filter in ('open', 'overdue', 'paid'):
        invoices = [inv for inv in invoices if inv.status == status_filter]

    # Summary stats
    total_outstanding = sum(inv.balance for inv in Invoice.query.all() if inv.balance > 0)
    overdue_count     = sum(1 for inv in Invoice.query.all() if inv.is_overdue)
    paid_count        = sum(1 for inv in Invoice.query.all() if inv.status == 'paid')

    return render_template('index.html',
                           invoices=invoices,
                           search=search,
                           status_filter=status_filter,
                           total_outstanding=total_outstanding,
                           overdue_count=overdue_count,
                           paid_count=paid_count)


@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        files = request.files.getlist('pdf_files')
        if not files or all(f.filename == '' for f in files):
            flash('No files selected.', 'warning')
            return redirect(request.url)

        results = []
        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(save_path)

                try:
                    data = extract_invoice_data(save_path)

                    # Skip duplicates
                    if data['invoice_number'] and Invoice.query.filter_by(invoice_number=data['invoice_number']).first():
                        results.append({'file': filename, 'status': 'skipped', 'reason': 'Duplicate invoice #'})
                        continue

                    invoice = Invoice(
                        company_name   = data['company_name']   or 'Unknown',
                        invoice_number = data['invoice_number'] or filename,
                        order_number   = data['order_number'],
                        account_number = data['account_number'],
                        date_created   = data['date_created'],
                        due_date       = data['due_date'],
                        amount_due     = data['amount_due']     or 0.0,
                        balance        = data['balance']        or 0.0,
                        pdf_filename   = filename,
                    )
                    db.session.add(invoice)
                    db.session.commit()
                    results.append({'file': filename, 'status': 'success', 'invoice': data['invoice_number']})

                except Exception as e:
                    results.append({'file': filename, 'status': 'error', 'reason': str(e)})
            else:
                results.append({'file': file.filename, 'status': 'error', 'reason': 'Not a PDF'})

        return render_template('upload_results.html', results=results)

    return render_template('upload.html')


@app.route('/invoice/<int:invoice_id>')
def invoice_detail(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    return render_template('invoice_detail.html', invoice=invoice)


@app.route('/invoice/<int:invoice_id>/payment', methods=['POST'])
def log_payment(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    amount = float(request.form.get('amount', 0))
    note   = request.form.get('note', '').strip()
    paid_on_raw = request.form.get('paid_on', '')

    try:
        paid_on = datetime.strptime(paid_on_raw, '%Y-%m-%d').date()
    except ValueError:
        paid_on = datetime.utcnow().date()

    if amount <= 0:
        flash('Payment amount must be greater than zero.', 'danger')
        return redirect(url_for('invoice_detail', invoice_id=invoice_id))

    payment = Payment(invoice_id=invoice_id, amount=amount, note=note, paid_on=paid_on)
    invoice.balance = max(0.0, round(invoice.balance - amount, 2))

    db.session.add(payment)
    db.session.commit()

    flash(f'Payment of ${amount:,.2f} logged successfully.', 'success')
    return redirect(url_for('invoice_detail', invoice_id=invoice_id))


@app.route('/invoice/<int:invoice_id>/delete', methods=['POST'])
def delete_invoice(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    db.session.delete(invoice)
    db.session.commit()
    flash('Invoice deleted.', 'info')
    return redirect(url_for('index'))


if __name__ == '__main__':
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    app.run(debug=True)
