import streamlit as st
import fitz
from pptx import Presentation
import os
import shutil
import tempfile
import uuid
import time
from utils.processors import PDFProcessor, PPTXProcessor
from utils import error_codes
from werkzeug.utils import secure_filename

# --- Configuration ---
st.set_page_config(
    page_title="Gamma Studio",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="collapsed",
    menu_items={
        'Get Help': None,
        'Report a bug': None,
        'About': "Gamma Studio Watermark Remover"
    }
)

# --- Custom Styling (Dark/Studio Theme) ---
st.markdown("""
<style>
    /* Global Background - deeper black/zinc */
    .stApp {
        background-color: #09090b;
        color: #f4f4f5;
    }
    
    /* Header Container */
    .st-emotion-cache-1y4p8pa {
        padding-top: 2rem;
    }

    /* File Uploader - Custom styling */
    .stFileUploader section[data-testid="stFileUploaderDropzone"] {
        background-color: #18181b;
        border: 2px dashed #3f3f46;
        border-radius: 12px;
        color: #a1a1aa;
        padding: 40px;
        transition: all 0.2s;
    }
    
    .stFileUploader section[data-testid="stFileUploaderDropzone"]:hover {
        border-color: #8b5cf6;
        background-color: rgba(139, 92, 246, 0.05);
    }

    /* Buttons - Primary/Secondary override */
    .stButton button {
        border-radius: 8px;
        font-weight: 600;
        border: none;
        transition: all 0.2s;
    }
    
    /* Primary (Process) */
    div[data-testid="stButton"] button {
        background-color: #8b5cf6;
        color: white;
    }
    div[data-testid="stButton"] button:hover {
        background-color: #7c3aed;
        transform: translateY(-2px);
    }

    /* Progress Bar */
    .stProgress > div > div > div > div {
        background-color: #8b5cf6;
    }
    
    /* Success Box */
    .stSuccess {
        background-color: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.2);
        color: #10b981;
    }

    /* Card-like containers for results */
    .result-card {
        background-color: #18181b;
        padding: 20px;
        border-radius: 12px;
        border: 1px solid #3f3f46;
        margin-bottom: 12px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    
    h1, h2, h3 {
        font-family: 'Inter', sans-serif;
        color: #f4f4f5;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
</style>
""", unsafe_allow_html=True)

# --- State Management ---
if "processed_files" not in st.session_state:
    st.session_state.processed_files = [] # List of tuples: (original_name, download_path, result_obj)

# --- Setup Processors ---
pdf_processor = PDFProcessor()
pptx_processor = PPTXProcessor()

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "outputs"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# --- Helper Functions ---
def get_file_extension(filename):
    return filename.split('.')[-1].lower() if '.' in filename else None

def process_file_logic(uploaded_file, progress_bar, status_text):
    """Handles logic for a single file within the Streamlit context."""
    
    # 1. Save Upload
    original_filename = secure_filename(uploaded_file.name)
    ext = get_file_extension(uploaded_filename := uploaded_file.name)
    
    if not ext: 
        ext = "pdf" if uploaded_file.type == "application/pdf" else "pptx"

    temp_input_path = os.path.join(UPLOAD_FOLDER, f"temp_{uuid.uuid4().hex}.{ext}")
    
    with open(temp_input_path, "wb") as f:
        f.write(uploaded_file.getbuffer())

    # 2. Setup Output path
    output_filename = f"processed_{original_filename}"
    # prevent double prefix
    if original_filename.startswith("processed_"): 
        output_filename = original_filename
        
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)

    # 3. Select Processor
    processor = None
    if ext == "pdf":
        processor = pdf_processor
    elif ext == "pptx":
        processor = pptx_processor
    
    if not processor:
        return {"success": False, "error": "Unsupported file type"}, None

    # Processing Callback
    def progress_callback_wrapper(step, current, total):
        pct = int((current / total) * 100) if total > 0 else 0
        progress_slot.progress(pct, text=f"{step}: {current}/{total}")
    
    try:
        # Run processing
        result = processor.process(temp_input_path, output_path, original_filename, progress_callback_wrapper)
        
        progress_slot.progress(100, text="Completed")
        
        # Cleanup temp
        try: os.unlink(temp_input_path) 
        except: pass
        
        return result, output_path

    except Exception as e:
        return {"success": False, "error": str(e)}, None


# --- Main App Interface ---

# Header
st.title("✨ Gamma Studio")
st.markdown("### AI Watermark Remover")

# 1. File Upload
uploaded_files = st.file_uploader(
    "Drop your files here", 
    type=["pdf", "pptx"], 
    accept_multiple_files=True
)

# 2. Process Button
start_process = st.button("🚀 Process All Files", type="primary", disabled=not uploaded_files)

if start_process and uploaded_files:
    # Clear previous results
    st.session_state.processed_files = []
    
    for idx, file in enumerate(uploaded_files):
        with st.container():
            st.markdown(f"**Processing: {file.name}**")
            progress_slot = st.empty()
            
            # Logic call
            res, path = process_file_logic(file, progress_slot, None)
            
            if res and res.get("success"):
                st.success(f"Done! {res['message']}")
                st.session_state.processed_files.append({
                    "name": file.name,
                    "path": path,
                    "out_name": os.path.basename(path)
                })
            else:
                if res and res.get("has_watermark") is False:
                     st.warning(f"No watermark detected in {file.name}")
                else:
                     st.error(f"Failed: {res.get('error', 'Unknown error')}")
            st.divider()

# 3. Downloads
if st.session_state.processed_files:
    st.markdown("### 🎉 Ready for Download")
    for idx, item in enumerate(st.session_state.processed_files):
        col1, col2 = st.columns([3, 1])
        with col1:
            st.write(f"📄 {item['out_name']}")
        with col2:
            try:
                with open(item['path'], "rb") as f:
                    file_bytes = f.read()  # Read once
                    st.download_button(
                        label="Download",
                        data=file_bytes,
                        file_name=item['out_name'],
                        mime="application/pdf" if item['out_name'].endswith('.pdf') else "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                        key=f"dl_btn_{idx}"
                    )
            except Exception as e:
                st.error("File missing")
