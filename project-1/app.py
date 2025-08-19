from datetime import datetime
from flask import Flask, jsonify, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from PyPDF2 import PdfReader
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///exam.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

from flask_login import LoginManager, login_required, login_user

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  
from flask_login import UserMixin

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Database models
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    score = db.Column(db.Integer, default=0)

class Topic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey('topic.id'), nullable=False)
    question_text = db.Column(db.String(255), nullable=False)
    option_1 = db.Column(db.String(100), nullable=False)
    option_2 = db.Column(db.String(100), nullable=False)
    option_3 = db.Column(db.String(100), nullable=False)
    option_4 = db.Column(db.String(100), nullable=False)
    correct_answer = db.Column(db.String(100), nullable=False)  # Add the correct_answer field
    
    topic = db.relationship('Topic', backref=db.backref('questions', lazy=True))


class ExamAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    topic_id = db.Column(db.Integer, db.ForeignKey('topic.id'), nullable=False)
    time_taken = db.Column(db.Integer, nullable=False)  # Store time taken for exam in minutes
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    recorded_video_filename = db.Column(db.String(100), nullable=True)

    user = db.relationship('User', backref=db.backref('exam_attempts', lazy=True))
    topic = db.relationship('Topic', backref=db.backref('exam_attempts', lazy=True))


# Admin credentials
admin_username = "admin"
admin_password = "admin123"

# Routes

# Home route
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/rule')
def rule():
    return render_template('rule.html')


# Admin login
@app.route('/admin', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == admin_username and password == admin_password:
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid credentials. Try again.', 'danger')
    return render_template('admin_login.html')

# Admin dashboard
@app.route('/admin/dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if request.method == 'POST':
        file = request.files['pdf_file']
        if file and file.filename.endswith('.pdf'):
            filename = os.path.join('uploads', file.filename)
            file.save(filename)
            extract_questions_from_pdf(filename)
            flash('PDF uploaded and questions extracted successfully.', 'success')
            return redirect(url_for('admin_dashboard'))
    return render_template('admin_dashboard.html')

def extract_questions_from_pdf(pdf_path):
    reader = PdfReader(pdf_path)
    topics = set()
    questions = []

    for page_num in range(len(reader.pages)):
        page = reader.pages[page_num]
        text = page.extract_text()
        lines = text.splitlines()

        current_topic = None
        current_question = None
        options = []
        correct_answer = None

        for line in lines:
            line = line.strip()

            # Example: Topic extraction
            if line.lower().startswith('topic'):
                current_topic = line.split(':')[-1].strip()
                topics.add(current_topic)

            # Example: Question extraction
            elif line.startswith('Q:'):
                if current_question:
                    questions.append((current_topic, current_question, options, correct_answer))
                current_question = line.split('Q: ')[-1].strip()
                options = []  # Reset options for new question
                correct_answer = None  # Reset the correct answer for the new question

            # Example: Option extraction
            elif line.startswith('A)') or line.startswith('B)') or line.startswith('C)') or line.startswith('D)'):
                options.append(line)

            # Look for the line that defines the correct answer, e.g., 'Ans: B'
            elif line.lower().startswith('ans:'):
                correct_answer = line.split(':')[-1].strip().upper()  # Extract the correct answer and normalize

        # Append the last question after the loop
        if current_question:
            questions.append((current_topic, current_question, options, correct_answer))

    # Save topics and questions to DB
    for topic in topics:
        new_topic = Topic(name=topic)
        db.session.add(new_topic)
    db.session.commit()

    for topic_name, question_text, options, correct_answer in questions:
        topic = Topic.query.filter_by(name=topic_name).first()

        if topic:
            # Ensure that the correct answer is one of the options (A, B, C, D)
            if correct_answer and correct_answer in ['A', 'B', 'C', 'D']:
                question = Question(
                    topic_id=topic.id,
                    question_text=question_text,
                    option_1=options[0] if len(options) > 0 else '',
                    option_2=options[1] if len(options) > 1 else '',
                    option_3=options[2] if len(options) > 2 else '',
                    option_4=options[3] if len(options) > 3 else '',
                    correct_answer=correct_answer  # Store the correct answer dynamically
                )
                db.session.add(question)
    db.session.commit()

from werkzeug.security import generate_password_hash

# User registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # Check if username already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
        else:
            # Hash the password using pbkdf2:sha256 method
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

            # Create new user with hashed password
            new_user = User(username=username, password=hashed_password)
            db.session.add(new_user)
            db.session.commit()

            flash('User registered successfully!', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')


from werkzeug.security import check_password_hash

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            # Check if this user has already taken an exam
            existing_attempt = ExamAttempt.query.filter_by(user_id=user.id).first()
            if existing_attempt:
                flash("You have already attempted the exam. You cannot log in again.", "danger")
                return redirect(url_for('login'))

            login_user(user)
            flash('Logged in successfully!', 'success')
            return redirect(url_for('rule'))
        else:
            flash('Invalid username or password', 'error')

    return render_template('login.html')

# User dashboard
@app.route('/user_dashboard', methods=['GET'])
@login_required
def user_dashboard():
    topics = Topic.query.all()
    return render_template('user_dashboard.html', topics=topics)

import time
from datetime import datetime
import time
from datetime import datetime
from flask_login import current_user  

@app.route('/show_exam/<int:topic_id>', methods=['GET', 'POST'])
@login_required
def show_exam(topic_id):
    topic = Topic.query.get_or_404(topic_id)
    questions = Question.query.filter_by(topic_id=topic.id).all()

    existing_attempt = ExamAttempt.query.filter_by(user_id=current_user.id, topic_id=topic.id).first()
    if existing_attempt:
        flash("You have already attempted this exam.", "warning")
        return redirect(url_for('user_dashboard'))

    if request.method == 'POST':
        user_answers = request.form.to_dict()
        start_time = request.form['start_time']
        end_time = time.time()

        time_taken_seconds = end_time - float(start_time)
        time_taken_minutes = round(time_taken_seconds / 60, 2)

        correct_answers = 0
        total_questions = len(questions)

        for question in questions:
            user_answer = user_answers.get(f'question_{question.id}', '').strip().lower()
            correct_answer = question.correct_answer.strip().lower()

            if user_answer == correct_answer:
                correct_answers += 1

        score_percentage = (correct_answers / total_questions) * 100

        # Fetch the video filename from the session
        video_filename = session.get('video_filename', None)

        # Save the attempt to the DB
        attempt = ExamAttempt(
            user_id=current_user.id,
            score=int(score_percentage),
            topic_id=topic.id,
            time_taken=time_taken_minutes,
            timestamp=datetime.now(UTC),
            recorded_video_filename=video_filename
        )
        db.session.add(attempt)
        db.session.commit()

        # Clear the video filename from session
        session.pop('video_filename', None)

        return render_template('exam_result.html',
                               score=score_percentage,
                               time_taken=time_taken_minutes,
                               total_questions=total_questions,
                               correct_answers=correct_answers)

    return render_template('exam.html', topic=topic, questions=questions)



from datetime import datetime, UTC
@app.route('/exam_results/<int:attempt_id>')
def exam_results(attempt_id):
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    return render_template('exam_result.html', attempt=attempt)


@app.route('/view_results')
def view_results():

    exam_attempts = ExamAttempt.query.all()
    return render_template('view_results.html', exam_attempts=exam_attempts)


UPLOAD_FOLDER = 'uploads/video'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['ALLOWED_EXTENSIONS'] = {'webm'}

# Ensure the upload folder exists
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/upload_screen_record', methods=['POST'])
def upload_screen_record():
    if 'screen_record' not in request.files:
        flash('No file part')
        return redirect(request.url)
    
    file = request.files['screen_record']
    
    if file.filename == '':
        flash('No selected file')
        return redirect(request.url)
    
    if file and allowed_file(file.filename):
        # Get user ID from session (make sure user is logged in)
        user_id = session.get('user_id', 'unknown')

        # Build filename with user ID and timestamp
        filename = f'screen_record_user{user_id}_{int(time.time())}.webm'
        
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        flash('Screen recording uploaded successfully!')
        
        # Store the filename in session for later use
        session['video_filename'] = filename
        
        # Safely get the topic_id from the form
        topic_id = request.form.get('topic_id')
        if topic_id:
            return redirect(url_for('show_exam', topic_id=topic_id))
        else:
            flash('No topic ID provided. Redirecting to results page.')
            return redirect(url_for('view_results'))
    
    else:
        flash('Invalid file format. Only .webm files are allowed.')
        return redirect(request.url)

@app.route('/delete_attempt/<int:attempt_id>', methods=['POST'])
def delete_attempt(attempt_id):
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    db.session.delete(attempt)
    db.session.commit()
    flash('Exam attempt deleted successfully.', 'success')
    return redirect(url_for('view_results'))

from flask import send_from_directory
@app.route('/video/<filename>')
def video(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


from flask import Flask, render_template, Response, jsonify
import cv2
import time

face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

no_face_count = 0
face_absent_start = None

def gen_frames():
    global no_face_count, face_absent_start

    cap = cv2.VideoCapture(0)

    while True:
        success, frame = cap.read()
        if not success:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)

        current_time = time.time()

        if len(faces) == 0:
            if face_absent_start is None:
                face_absent_start = current_time
            elif current_time - face_absent_start >= 5:
                no_face_count += 1
                face_absent_start = None  # Reset timer so it doesn't keep adding
        else:
            face_absent_start = None  # Reset absence tracking

        warning_text = f""
        cv2.putText(frame, warning_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    1, (0, 0, 255), 2, cv2.LINE_AA)

        for (x, y, w, h) in faces:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

        ret, buffer = cv2.imencode('.jpg', frame)
        frame = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

    cap.release()

@app.route('/')
def index():
    return render_template('cam.html')

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/face_warning_count')
def face_warning_count():
    global no_face_count
    return jsonify({'no_face_count': no_face_count})

@app.route('/exam_kicked')
def exam_kicked():
    return render_template('exam_kicked.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
