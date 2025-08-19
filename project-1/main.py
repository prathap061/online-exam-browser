from flask import Flask, render_template, Response, session
import cv2

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Load Haar cascade for face detection
face_cascade = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')

import time

no_face_count = 0
last_face_time = time.time()
face_absent_start = None  # Track when the absence started

def gen_frames():
    global no_face_count, last_face_time, face_absent_start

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
                face_absent_start = current_time  # Start tracking absence
            else:
                elapsed = current_time - face_absent_start
                if elapsed >= 5:
                    no_face_count += 1
                    face_absent_start = current_time  # Reset timer after count increment

            warning_text = f"No face detected! Count: {no_face_count}"
            cv2.putText(frame, warning_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                        1, (0, 0, 255), 2, cv2.LINE_AA)
        else:
            face_absent_start = None  # Reset absence tracking
            no_face_count = 0  # Optionally reset count if needed
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)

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

if __name__ == '__main__':
    app.run(debug=True)
