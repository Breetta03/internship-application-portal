import sqlite3
import os

DATABASE = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'portal.db')

def run_test():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. Register a test student if not exists
    cursor.execute("INSERT OR IGNORE INTO users (email, password_hash, full_name, role) VALUES ('student_test@portal.com', 'hash', 'Test Student', 'student')")
    conn.commit()
    
    cursor.execute("SELECT id FROM users WHERE email = 'student_test@portal.com'")
    student = cursor.fetchone()
    student_id = student['id']
    
    # Get a domain
    cursor.execute("SELECT id FROM domains LIMIT 1")
    domain = cursor.fetchone()
    if not domain:
        cursor.execute("INSERT INTO domains (name) VALUES ('Engineering')")
        conn.commit()
        cursor.execute("SELECT id FROM domains LIMIT 1")
        domain = cursor.fetchone()
    domain_id = domain['id']
    
    # 2. Create an internship
    cursor.execute("INSERT INTO internships (title, domain_id, description, requirements, location) VALUES ('Software Intern', ?, 'Desc', 'Reqs', 'Remote')", (domain_id,))
    conn.commit()
    
    internship_id = cursor.lastrowid
    print(f"Created Internship ID: {internship_id}")
    
    # 3. Create an application (default status is 'Applied')
    cursor.execute("INSERT OR REPLACE INTO applications (student_id, internship_id, resume_filename, status) VALUES (?, ?, 'resume.pdf', 'Applied')", (student_id, internship_id))
    conn.commit()
    
    cursor.execute("SELECT last_insert_rowid()")
    app_id = cursor.fetchone()[0]
    print(f"Created Application ID: {app_id}")
    
    # Query student dashboard status before update
    cursor.execute("""
        SELECT (SELECT status FROM applications WHERE student_id = ? AND internship_id = i.id) AS app_status
        FROM internships i WHERE i.id = ?
    """, (student_id, internship_id))
    status_before = cursor.fetchone()['app_status']
    print(f"Status before update: {status_before}")
    
    # 4. Admin updates status to 'Accepted'
    cursor.execute("UPDATE applications SET status = 'Accepted' WHERE id = ?", (app_id,))
    conn.commit()
    print("Admin updated status to 'Accepted'. Committed.")
    
    # Query student dashboard status after update
    cursor.execute("""
        SELECT (SELECT status FROM applications WHERE student_id = ? AND internship_id = i.id) AS app_status
        FROM internships i WHERE i.id = ?
    """, (student_id, internship_id))
    status_after = cursor.fetchone()['app_status']
    print(f"Status after update: {status_after}")
    
    # Cleanup test data
    cursor.execute("DELETE FROM applications WHERE student_id = ?", (student_id,))
    cursor.execute("DELETE FROM internships WHERE id = ?", (internship_id,))
    cursor.execute("DELETE FROM users WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    run_test()
