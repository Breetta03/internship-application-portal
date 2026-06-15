import sqlite3
import os

DATABASE = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'portal.db')

def run_test():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Register test user
    cursor.execute("INSERT OR IGNORE INTO users (email, password_hash, full_name, role) VALUES ('student_str@portal.com', 'hash', 'Test Str', 'student')")
    conn.commit()
    cursor.execute("SELECT id FROM users WHERE email = 'student_str@portal.com'")
    student_id = cursor.fetchone()[0]
    
    # Create application
    cursor.execute("INSERT OR REPLACE INTO applications (student_id, internship_id, resume_filename, status) VALUES (?, 1, 'res.pdf', 'Applied')", (student_id,))
    conn.commit()
    cursor.execute("SELECT id FROM applications WHERE student_id = ? AND internship_id = 1", (student_id,))
    app_id = cursor.fetchone()[0]
    
    print(f"App ID (int): {app_id}")
    
    # Try updating status using string ID
    cursor.execute("UPDATE applications SET status = 'Under Review' WHERE id = ?", (str(app_id),))
    conn.commit()
    
    # Query status
    cursor.execute("SELECT status FROM applications WHERE id = ?", (app_id,))
    status = cursor.fetchone()[0]
    print(f"Status after updating with string ID: {status}")
    
    # Clean up
    cursor.execute("DELETE FROM applications WHERE student_id = ?", (student_id,))
    cursor.execute("DELETE FROM users WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()

if __name__ == '__main__':
    run_test()
