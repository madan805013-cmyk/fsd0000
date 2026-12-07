import os
from dotenv import load_dotenv
load_dotenv()
BASE = os.path.dirname(os.path.abspath(__file__))
SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()
DATABASE_PATH = os.getenv("DATABASE_PATH", os.path.join(BASE, "flavorgenie.db"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
HF_TOKEN = os.getenv("HUGGINGFACE_API_TOKEN", "")
HF_VIDEO_MODEL = os.getenv("HF_VIDEO_MODEL", "Lightricks/LTX-Video")
UPLOAD_DIR = os.path.join(BASE, "static", "uploads")
VIDEO_DIR = os.path.join(BASE, "static", "videos")
MAX_UPLOAD = 5 * 1024 * 1024
