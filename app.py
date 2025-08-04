import cv2
from flask import Flask, render_template, Response
import threading
import time
import atexit

app = Flask(__name__)

class VideoCamera:
    def __init__(self):
        # Initialize the camera (0 is usually the default USB webcam)
        self.video = cv2.VideoCapture(0)
        
        # Optimize settings for lower CPU usage
        self.video.set(cv2.CAP_PROP_FRAME_WIDTH, 854)  # Smaller resolution
        self.video.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)  # 16:9 aspect ratio
        self.video.set(cv2.CAP_PROP_FPS,30)  # Lower FPS
        self.video.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Reduce buffer
        
        # Try to use hardware acceleration if available
        self.video.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('M','J','P','G'))
        
        # Check if camera is opened
        if not self.video.isOpened():
            raise Exception("Could not open video device")
        
        self.lock = threading.Lock()
        self.frame_skip = 2  # Skip frames to reduce processing
        self.frame_count = 0
        
    def __del__(self):
        self.release()
    
    def release(self):
        if hasattr(self, 'video') and self.video is not None:
            self.video.release()
            self.video = None
    
    def get_frame(self):
        with self.lock:
            if self.video is None:
                return None
            
            # Skip frames to reduce CPU load
            self.frame_count += 1
            if self.frame_count % self.frame_skip != 0:
                success, _ = self.video.read()  # Read and discard frame
                return None
                
            success, image = self.video.read()
            if not success:
                return None
            
            # Encode with lower quality to reduce CPU usage
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 70]  # 70% quality
            ret, jpeg = cv2.imencode('.jpg', image, encode_param)
            return jpeg.tobytes()

# Global camera instance
camera = None

def cleanup_camera():
    global camera
    if camera is not None:
        camera.release()
        camera = None

def get_camera():
    global camera
    if camera is None:
        camera = VideoCamera()
    return camera

def generate_frames():
    """Generate frame by frame from camera"""
    camera = get_camera()
    while True:
        frame = camera.get_frame()
        if frame is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        else:
            # Longer sleep to reduce CPU usage
            time.sleep(0.067)  # ~15 FPS

@app.route('/')
def index():
    """Video streaming home page."""
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Video streaming route. Put this in the src attribute of an img tag."""
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/status')
def status():
    """Check camera status"""
    try:
        camera = get_camera()
        return {"status": "Camera is working", "resolution": "854x480", "fps": "15"}, 200
    except Exception as e:
        return {"status": "Camera error", "error": str(e)}, 500

# Register cleanup function
atexit.register(cleanup_camera)

if __name__ == '__main__':
    try:
        print("Starting webcam streaming server...")
        print("Open your browser and go to http://localhost:5001")
        app.run(host='0.0.0.0', port=5001, debug=True, threaded=True)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        if camera:
            del camera
