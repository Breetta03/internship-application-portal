import os
import sqlite3
import logging
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, g, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'super-secret-key-for-internship-portal-129381')

# Database Config
DATABASE = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'portal.db')

# Upload Config
UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB limit

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Mail Config
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.mailtrap.io') # Default placeholder
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 2525))
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', 'True').lower() == 'true'
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', '')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER', 'portal-noreply@example.com')

mail = Mail(app)

# Helper function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# SQLite Database Helpers
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        # Enable foreign key support
        db.execute("PRAGMA foreign_keys = ON;")
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """Initialize the SQLite database and create tables if they do not exist."""
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        
        # 1. Users Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student', 'admin'))
            )
        ''')
        
        # 2. Domains Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS domains (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        ''')
        
        # 3. Internships Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS internships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                domain_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                requirements TEXT NOT NULL,
                location TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(domain_id) REFERENCES domains(id) ON DELETE CASCADE
            )
        ''')
        
        # 4. Applications Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                internship_id INTEGER NOT NULL,
                resume_filename TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Applied' CHECK(status IN ('Applied', 'Under Review', 'Accepted', 'Rejected')),
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, internship_id),
                FOREIGN KEY(student_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(internship_id) REFERENCES internships(id) ON DELETE CASCADE
            )
        ''')
        
        # Seed default Admin user if not exists
        cursor.execute("SELECT * FROM users WHERE role = 'admin'")
        admin = cursor.fetchone()
        if not admin:
            admin_email = "admin@portal.com"
            admin_password = "Admin123"
            hashed_pw = generate_password_hash(admin_password)
            cursor.execute(
                "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                (admin_email, hashed_pw, "System Administrator", "admin")
            )
            logger.info(f"Default admin account seeded: {admin_email} / {admin_password}")
            
        # Seed some initial domains if empty
        cursor.execute("SELECT COUNT(*) FROM domains")
        if cursor.fetchone()[0] == 0:
            initial_domains = ["Software Engineering", "Data Science", "Web Development", "Product Management", "UI/UX Design"]
            for dom in initial_domains:
                cursor.execute("INSERT INTO domains (name) VALUES (?)", (dom,))
            logger.info("Initial domains seeded.")
            
        db.commit()

# Authentication & Route Protection Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in as Admin to access this page.", "warning")
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash("Access denied. Admin permissions required.", "danger")
            return redirect(url_for('student_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Please log in as Student to access this page.", "warning")
            return redirect(url_for('login'))
        if session.get('role') != 'student':
            flash("Access denied. Student permissions required.", "danger")
            return redirect(url_for('admin_dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# Context Processor to share layout variables
@app.context_processor
def inject_user():
    return dict(
        current_user_name=session.get('full_name'),
        current_user_role=session.get('role')
    )

# Prevent caching of dynamic routes to ensure latest database states are shown
@app.after_request
def add_header(response):
    if request.path.startswith('/static/'):
        return response
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, public, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Send Notification Email Helper
def send_application_notification(student_name, student_email, internship_title, internship_domain):
    """Sends an email notification to all admins about a new internship application."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT email FROM users WHERE role = 'admin'")
    admin_emails = [row['email'] for row in cursor.fetchall()]
    
    if not admin_emails:
        logger.warning("No admin users found to send email notifications to.")
        return
        
    subject = f"New Application: {student_name} for {internship_title}"
    body = f"""
Hello Administrator,

A student has applied for an internship through the portal.

Candidate Details:
------------------
Name: {student_name}
Email: {student_email}

Internship Details:
-------------------
Position: {internship_title}
Domain: {internship_domain}

You can review this application and download the candidate's resume by logging into the Admin Dashboard.

Regards,
Internship Application Portal System
"""
    
    try:
        # Check if username or server is configured, if not, do not throw SMTP exceptions
        if not app.config['MAIL_USERNAME'] or app.config['MAIL_SERVER'] in ['smtp.mailtrap.io', '']:
            raise ConnectionError("SMTP credentials not fully configured.")
            
        msg = Message(subject=subject, recipients=admin_emails, body=body)
        mail.send(msg)
        logger.info(f"Notification email successfully sent to {admin_emails}")
    except Exception as e:
        logger.warning(f"Could not send email notification: {e}")
        # Log email contents in terminal for debugging/assessment
        logger.info("============== MOCK EMAIL SENT TO CONSOLE ==============")
        logger.info(f"To: {admin_emails}")
        logger.info(f"Subject: {subject}")
        logger.info(body)
        logger.info("========================================================")

# --- Routes ---

# Home Page
@app.route('/')
def index():
    if 'user_id' in session:
        if session.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('student_dashboard'))
    return render_template('index.html')

# Registration Page
@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not full_name or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for('register'))
            
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for('register'))
            
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            flash("Email is already registered. Please login.", "danger")
            return redirect(url_for('register'))
            
        hashed_pw = generate_password_hash(password)
        try:
            cursor.execute(
                "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, 'student')",
                (full_name, email, hashed_pw)
            )
            db.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('login'))
        except Exception as e:
            logger.error(f"Registration Error: {e}")
            flash("An error occurred. Please try again.", "danger")
            
    return render_template('register.html')

# Login Page
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password')
        
        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return redirect(url_for('login'))
            
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['email'] = user['email']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            
            flash(f"Welcome back, {user['full_name']}!", "success")
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('student_dashboard'))
        else:
            flash("Invalid email or password.", "danger")
            
    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.clear()
    flash("You have successfully logged out.", "success")
    return redirect(url_for('login'))

# --- STUDENT ROUTES ---

# Student Dashboard
@app.route('/student/dashboard')
@student_required
def student_dashboard():
    db = get_db()
    cursor = db.cursor()
    
    # Get all domains for filtering
    cursor.execute("SELECT * FROM domains ORDER BY name ASC")
    domains = cursor.fetchall()
    
    # Filter logic
    selected_domain = request.args.get('domain', '')
    search_query = request.args.get('search', '')
    
    query = """
        SELECT i.*, d.name AS domain_name, 
               (SELECT status FROM applications WHERE student_id = ? AND internship_id = i.id) AS app_status
        FROM internships i
        JOIN domains d ON i.domain_id = d.id
        WHERE 1=1
    """
    params = [session['user_id']]
    
    if selected_domain:
        query += " AND i.domain_id = ?"
        params.append(selected_domain)
        
    if search_query:
        query += " AND (i.title LIKE ? OR i.description LIKE ?)"
        params.append(f"%{search_query}%")
        params.append(f"%{search_query}%")
        
    query += " ORDER BY i.created_at DESC"
    
    cursor.execute(query, params)
    internships = cursor.fetchall()
    
    # Get student's application history
    cursor.execute("""
        SELECT a.status, a.applied_at, a.resume_filename, i.title, d.name AS domain_name
        FROM applications a
        JOIN internships i ON a.internship_id = i.id
        JOIN domains d ON i.domain_id = d.id
        WHERE a.student_id = ?
        ORDER BY a.applied_at DESC
    """, (session['user_id'],))
    applications = cursor.fetchall()
    
    return render_template('student_dashboard.html', 
                           internships=internships, 
                           domains=domains, 
                           selected_domain=selected_domain,
                           search_query=search_query,
                           applications=applications)

# Apply Page
@app.route('/student/apply/<int:internship_id>', methods=['GET', 'POST'])
@student_required
def student_apply(internship_id):
    db = get_db()
    cursor = db.cursor()
    
    # Verify internship exists
    cursor.execute("""
        SELECT i.*, d.name as domain_name 
        FROM internships i 
        JOIN domains d ON i.domain_id = d.id 
        WHERE i.id = ?
    """, (internship_id,))
    internship = cursor.fetchone()
    
    if not internship:
        flash("Internship not found.", "danger")
        return redirect(url_for('student_dashboard'))
        
    # Check if student already applied
    cursor.execute("SELECT id FROM applications WHERE student_id = ? AND internship_id = ?", 
                   (session['user_id'], internship_id))
    existing_app = cursor.fetchone()
    if existing_app:
        flash("You have already applied for this internship.", "warning")
        return redirect(url_for('student_dashboard'))
        
    if request.method == 'POST':
        if 'resume' not in request.files:
            flash("No file part selected.", "danger")
            return redirect(request.url)
            
        file = request.files['resume']
        if file.filename == '':
            flash("No file uploaded. Please select a PDF file.", "danger")
            return redirect(request.url)
            
        if file and allowed_file(file.filename):
            # Make a unique filename to prevent conflict (e.g. user_id_internship_id_filename.pdf)
            original_filename = secure_filename(file.filename)
            unique_filename = f"user_{session['user_id']}_job_{internship_id}_{original_filename}"
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            
            try:
                file.save(file_path)
                
                # Save application to DB
                cursor.execute(
                    "INSERT INTO applications (student_id, internship_id, resume_filename, status) VALUES (?, ?, ?, 'Applied')",
                    (session['user_id'], internship_id, unique_filename)
                )
                db.commit()
                
                # Send email notification to Admin
                send_application_notification(
                    student_name=session['full_name'],
                    student_email=session['email'],
                    internship_title=internship['title'],
                    internship_domain=internship['domain_name']
                )
                
                flash("Application submitted successfully!", "success")
                return redirect(url_for('student_dashboard'))
                
            except Exception as e:
                logger.error(f"Application submission error: {e}")
                # Remove file if db insert failed
                if os.path.exists(file_path):
                    os.remove(file_path)
                flash("An error occurred during application. Please try again.", "danger")
        else:
            flash("Invalid file format. Only PDF files are allowed.", "danger")
            
    return render_template('student_apply.html', internship=internship)


# --- ADMIN ROUTES ---

# Admin Dashboard (View applicants and status updates)
@app.route('/admin/dashboard', methods=['GET', 'POST'])
@admin_required
def admin_dashboard():
    db = get_db()
    cursor = db.cursor()
    
    # Handle Status Update POST request
    if request.method == 'POST':
        application_id = request.form.get('application_id')
        new_status = request.form.get('status')
        
        if not application_id or not new_status:
            flash("Invalid input values.", "danger")
        elif new_status not in ['Applied', 'Under Review', 'Accepted', 'Rejected']:
            flash("Invalid status value.", "danger")
        else:
            try:
                cursor.execute("UPDATE applications SET status = ? WHERE id = ?", (new_status, application_id))
                db.commit()
                flash("Application status updated successfully!", "success")
            except Exception as e:
                logger.error(f"Error updating status: {e}")
                flash("Could not update status.", "danger")
        return redirect(url_for('admin_dashboard'))
        
    # Get applicant metrics
    cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'student'")
    student_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM internships")
    internship_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM applications")
    application_count = cursor.fetchone()[0]
    
    # View all applicants details
    query = """
        SELECT a.id as app_id, a.status, a.applied_at, a.resume_filename,
               u.full_name as student_name, u.email as student_email,
               i.title as internship_title, d.name as domain_name
        FROM applications a
        JOIN users u ON a.student_id = u.id
        JOIN internships i ON a.internship_id = i.id
        JOIN domains d ON i.domain_id = d.id
        ORDER BY a.applied_at DESC
    """
    cursor.execute(query)
    applicants = cursor.fetchall()
    
    return render_template('admin_dashboard.html',
                           applicants=applicants,
                           student_count=student_count,
                           internship_count=internship_count,
                           application_count=application_count)

# Admin Resume Download Route
@app.route('/admin/download/<filename>')
@admin_required
def download_resume(filename):
    # Ensure filename is safe (prevents folder traversal)
    safe_name = secure_filename(filename)
    # Check if file exists in uploads folder
    if not os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], safe_name)):
        flash("File not found.", "danger")
        return redirect(url_for('admin_dashboard'))
    return send_from_directory(app.config['UPLOAD_FOLDER'], safe_name, as_attachment=True)

# Admin Domain Management & Postings View
@app.route('/admin/internships')
@admin_required
def admin_internships():
    db = get_db()
    cursor = db.cursor()
    
    # Fetch all domains
    cursor.execute("SELECT * FROM domains ORDER BY name ASC")
    domains = cursor.fetchall()
    
    # Fetch all internships with domain names
    cursor.execute("""
        SELECT i.*, d.name as domain_name,
               (SELECT COUNT(*) FROM applications WHERE internship_id = i.id) as applicant_count
        FROM internships i
        JOIN domains d ON i.domain_id = d.id
        ORDER BY i.created_at DESC
    """)
    internships = cursor.fetchall()
    
    return render_template('admin_internships.html', domains=domains, internships=internships)

# Admin: Add/Edit Domain
@app.route('/admin/domains/create', methods=['POST'])
@admin_required
def create_domain():
    name = request.form.get('name', '').strip()
    if not name:
        flash("Domain name cannot be empty.", "danger")
        return redirect(url_for('admin_internships'))
        
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO domains (name) VALUES (?)", (name,))
        db.commit()
        flash(f"Domain '{name}' created successfully!", "success")
    except sqlite3.IntegrityError:
        flash(f"Domain '{name}' already exists.", "danger")
    except Exception as e:
        logger.error(f"Error creating domain: {e}")
        flash("Error creating domain.", "danger")
        
    return redirect(url_for('admin_internships'))

@app.route('/admin/domains/edit/<int:domain_id>', methods=['POST'])
@admin_required
def edit_domain(domain_id):
    name = request.form.get('name', '').strip()
    if not name:
        flash("Domain name cannot be empty.", "danger")
        return redirect(url_for('admin_internships'))
        
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("UPDATE domains SET name = ? WHERE id = ?", (name, domain_id))
        db.commit()
        flash("Domain name updated successfully!", "success")
    except sqlite3.IntegrityError:
        flash("Domain name already exists.", "danger")
    except Exception as e:
        logger.error(f"Error updating domain: {e}")
        flash("Error updating domain.", "danger")
        
    return redirect(url_for('admin_internships'))

@app.route('/admin/domains/delete/<int:domain_id>', methods=['POST'])
@admin_required
def delete_domain(domain_id):
    db = get_db()
    cursor = db.cursor()
    try:
        # Check domain existence and verify cascade warnings
        cursor.execute("SELECT name FROM domains WHERE id = ?", (domain_id,))
        domain = cursor.fetchone()
        if not domain:
            flash("Domain not found.", "danger")
            return redirect(url_for('admin_internships'))
            
        cursor.execute("DELETE FROM domains WHERE id = ?", (domain_id,))
        db.commit()
        flash(f"Domain '{domain['name']}' and its associated internships deleted successfully.", "success")
    except Exception as e:
        logger.error(f"Error deleting domain: {e}")
        flash("Error deleting domain.", "danger")
        
    return redirect(url_for('admin_internships'))

# Admin: Create Internship
@app.route('/admin/internships/create', methods=['GET', 'POST'])
@admin_required
def create_internship():
    db = get_db()
    cursor = db.cursor()
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        domain_id = request.form.get('domain_id')
        location = request.form.get('location', '').strip()
        description = request.form.get('description', '').strip()
        requirements = request.form.get('requirements', '').strip()
        
        if not title or not domain_id or not location or not description or not requirements:
            flash("All fields are required.", "danger")
        else:
            try:
                cursor.execute(
                    "INSERT INTO internships (title, domain_id, location, description, requirements) VALUES (?, ?, ?, ?, ?)",
                    (title, domain_id, location, description, requirements)
                )
                db.commit()
                flash("Internship posting created successfully!", "success")
                return redirect(url_for('admin_internships'))
            except Exception as e:
                logger.error(f"Error creating internship: {e}")
                flash("Error creating internship.", "danger")
                
    cursor.execute("SELECT * FROM domains ORDER BY name ASC")
    domains = cursor.fetchall()
    return render_template('admin_internship_form.html', domains=domains, internship=None)

# Admin: Edit Internship
@app.route('/admin/internships/edit/<int:internship_id>', methods=['GET', 'POST'])
@admin_required
def edit_internship(internship_id):
    db = get_db()
    cursor = db.cursor()
    
    # Verify internship exists
    cursor.execute("SELECT * FROM internships WHERE id = ?", (internship_id,))
    internship = cursor.fetchone()
    if not internship:
        flash("Internship not found.", "danger")
        return redirect(url_for('admin_internships'))
        
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        domain_id = request.form.get('domain_id')
        location = request.form.get('location', '').strip()
        description = request.form.get('description', '').strip()
        requirements = request.form.get('requirements', '').strip()
        
        if not title or not domain_id or not location or not description or not requirements:
            flash("All fields are required.", "danger")
        else:
            try:
                cursor.execute("""
                    UPDATE internships 
                    SET title = ?, domain_id = ?, location = ?, description = ?, requirements = ? 
                    WHERE id = ?
                """, (title, domain_id, location, description, requirements, internship_id))
                db.commit()
                flash("Internship posting updated successfully!", "success")
                return redirect(url_for('admin_internships'))
            except Exception as e:
                logger.error(f"Error editing internship: {e}")
                flash("Error updating internship.", "danger")
                
    cursor.execute("SELECT * FROM domains ORDER BY name ASC")
    domains = cursor.fetchall()
    return render_template('admin_internship_form.html', domains=domains, internship=internship)

# Admin: Delete Internship
@app.route('/admin/internships/delete/<int:internship_id>', methods=['POST'])
@admin_required
def delete_internship(internship_id):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM internships WHERE id = ?", (internship_id,))
        db.commit()
        flash("Internship posting deleted successfully.", "success")
    except Exception as e:
        logger.error(f"Error deleting internship: {e}")
        flash("Error deleting internship.", "danger")
        
    return redirect(url_for('admin_internships'))

# Entry point
if __name__ == '__main__':
    # Initialize the database and set up tables
    init_db()
    # Start local dev server
    app.run(debug=True, host='127.0.0.1', port=5000)
