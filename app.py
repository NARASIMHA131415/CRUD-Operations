from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import os

app = Flask(__name__)
DATABASE = 'database.db'


def get_db():
    """Create database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database with table"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            age INTEGER NOT NULL,
            course TEXT NOT NULL,
            grade TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Insert sample data if table is empty
    cursor.execute('SELECT COUNT(*) FROM students')
    count = cursor.fetchone()[0]
    
    if count == 0:
        sample_data = [
            ('Alice Johnson', 'alice@example.com', 20, 'Computer Science', 'A'),
            ('Bob Smith', 'bob@example.com', 22, 'Mathematics', 'B+'),
            ('Carol White', 'carol@example.com', 21, 'Physics', 'A-'),
            ('David Brown', 'david@example.com', 23, 'Chemistry', 'B'),
            ('Eva Green', 'eva@example.com', 20, 'Biology', 'A+'),
        ]
        cursor.executemany(
            'INSERT INTO students (name, email, age, course, grade) VALUES (?, ?, ?, ?, ?)',
            sample_data
        )
    
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
#  READ - List all students
# ─────────────────────────────────────────────
@app.route('/')
def index():
    conn = get_db()
    
    # Search functionality
    search = request.args.get('search', '')
    filter_course = request.args.get('course', '')
    
    query = 'SELECT * FROM students WHERE 1=1'
    params = []
    
    if search:
        query += ' AND (name LIKE ? OR email LIKE ?)'
        params.extend([f'%{search}%', f'%{search}%'])
    
    if filter_course:
        query += ' AND course = ?'
        params.append(filter_course)
    
    query += ' ORDER BY created_at DESC'
    
    cursor = conn.cursor()
    cursor.execute(query, params)
    students = cursor.fetchall()
    
    # Get all unique courses for filter dropdown
    cursor.execute('SELECT DISTINCT course FROM students ORDER BY course')
    courses = [row['course'] for row in cursor.fetchall()]
    
    # Stats for dashboard
    cursor.execute('SELECT COUNT(*) as total FROM students')
    total = cursor.fetchone()['total']
    
    cursor.execute("SELECT COUNT(*) as count FROM students WHERE grade LIKE 'A%'")
    top_students = cursor.fetchone()['count']
    
    conn.close()
    
    return render_template('index.html',
                           students=students,
                           search=search,
                           filter_course=filter_course,
                           courses=courses,
                           total=total,
                           top_students=top_students)


# ─────────────────────────────────────────────
#  CREATE - Add new student
# ─────────────────────────────────────────────
@app.route('/add', methods=['GET', 'POST'])
def add():
    error = None
    success = None
    form_data = {}

    if request.method == 'POST':
        name   = request.form.get('name', '').strip()
        email  = request.form.get('email', '').strip()
        age    = request.form.get('age', '').strip()
        course = request.form.get('course', '').strip()
        grade  = request.form.get('grade', '').strip()

        form_data = {'name': name, 'email': email,
                     'age': age, 'course': course, 'grade': grade}

        # ── Validation ──
        errors = []
        if not name:
            errors.append('Name is required.')
        if not email or '@' not in email:
            errors.append('A valid email is required.')
        if not age or not age.isdigit() or not (10 <= int(age) <= 100):
            errors.append('Age must be a number between 10 and 100.')
        if not course:
            errors.append('Course is required.')
        if not grade:
            errors.append('Grade is required.')

        if errors:
            error = ' | '.join(errors)
        else:
            try:
                conn = get_db()
                conn.execute(
                    'INSERT INTO students (name, email, age, course, grade) VALUES (?, ?, ?, ?, ?)',
                    (name, email, int(age), course, grade)
                )
                conn.commit()
                conn.close()
                return redirect(url_for('index', msg='added'))
            except sqlite3.IntegrityError:
                error = 'Email already exists. Please use a different email.'

    return render_template('add.html', error=error,
                           success=success, form_data=form_data)


# ─────────────────────────────────────────────
#  UPDATE - Edit existing student
# ─────────────────────────────────────────────
@app.route('/edit/<int:student_id>', methods=['GET', 'POST'])
def edit(student_id):
    conn = get_db()
    error = None

    if request.method == 'POST':
        name   = request.form.get('name', '').strip()
        email  = request.form.get('email', '').strip()
        age    = request.form.get('age', '').strip()
        course = request.form.get('course', '').strip()
        grade  = request.form.get('grade', '').strip()

        errors = []
        if not name:
            errors.append('Name is required.')
        if not email or '@' not in email:
            errors.append('A valid email is required.')
        if not age or not age.isdigit() or not (10 <= int(age) <= 100):
            errors.append('Age must be a number between 10 and 100.')
        if not course:
            errors.append('Course is required.')
        if not grade:
            errors.append('Grade is required.')

        if errors:
            error = ' | '.join(errors)
            student = conn.execute(
                'SELECT * FROM students WHERE id = ?', (student_id,)
            ).fetchone()
            conn.close()
            return render_template('edit.html', student=student, error=error)

        try:
            conn.execute(
                '''UPDATE students
                   SET name=?, email=?, age=?, course=?, grade=?
                   WHERE id=?''',
                (name, email, int(age), course, grade, student_id)
            )
            conn.commit()
            conn.close()
            return redirect(url_for('index', msg='updated'))
        except sqlite3.IntegrityError:
            error = 'Email already exists. Please use a different email.'
            student = {'id': student_id, 'name': name, 'email': email,
                       'age': age, 'course': course, 'grade': grade}
            return render_template('edit.html', student=student, error=error)

    # GET request – load current data
    student = conn.execute(
        'SELECT * FROM students WHERE id = ?', (student_id,)
    ).fetchone()
    conn.close()

    if not student:
        return redirect(url_for('index'))

    return render_template('edit.html', student=student, error=error)


# ─────────────────────────────────────────────
#  DELETE - Remove a student
# ─────────────────────────────────────────────
@app.route('/delete/<int:student_id>', methods=['POST'])
def delete(student_id):
    conn = get_db()
    conn.execute('DELETE FROM students WHERE id = ?', (student_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index', msg='deleted'))


# ─────────────────────────────────────────────
#  VIEW - Single student detail
# ─────────────────────────────────────────────
@app.route('/view/<int:student_id>')
def view(student_id):
    conn = get_db()
    student = conn.execute(
        'SELECT * FROM students WHERE id = ?', (student_id,)
    ).fetchone()
    conn.close()

    if not student:
        return redirect(url_for('index'))

    return render_template('view.html', student=student)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)