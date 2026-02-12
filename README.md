# ✨ Gamma Studio: Watermark Remover

A professional, local-first tool designed to strip the "Made with Gamma" branding from PDF and PowerPoint (.pptx) files. Featuring a modern "Studio" interface, batch processing, and privacy-focused local execution.

![Gamma Studio UI](https://img.shields.io/badge/UI-Gamma_Studio-purple?style=for-the-badge)
![Python](https://img.shields.io/badge/Compiled_with-Pure_Python-blue?style=for-the-badge&logo=python)
![Privacy](https://img.shields.io/badge/Privacy-100%25_Local-green?style=for-the-badge)

---

## 🚀 Key Features

- **🎨 Studio-Grade UI**: A sleek, dark-themed "Gamma Studio" interface built entirely in Python using Streamlit.
- **📦 Batch Processing**: Upload and process multiple files simultaneously with an intuitive queue system.
- **⚡ Real-time Updates**: Live step-by-step progress tracking (Detecting → Cleaning → Saving) for every file.
- **📑 Multi-Format Support**:
  - **PDF**: Heuristic detection of bottom-corner watermarks and target-domain hyperlinks.
  - **PowerPoint**: Deep-dive master layout cleaning to remove persistent branding globally.
- **🔒 Privacy First**: Your files never leave your machine. All processing is done locally, making it 100% offline-compatible.
- **🛠️ Mobile Optimized**: Fully responsive design for use on both desktop and mobile devices.

---

## 🛠️ Technology Stack

- **Frontend/UX**: [Streamlit](https://streamlit.io/)
- **PDF Engine**: [PyMuPDF (fitz)](https://pymupdf.readthedocs.io/)
- **PowerPoint Engine**: [python-pptx](https://python-pptx.readthedocs.io/)
- **Backend Foundation**: Python 3.10+

---

## ⚙️ Installation & Setup

### 1. Prerequisites
Ensure you have Python 3.10 or higher installed.

### 2. Clone the Repository
```bash
git clone https://github.com/roshan30-git/gamma-ai-watermark-remover.git
cd gamma-ai-watermark-remover
```

### 3. Set Up Virtual Environment (Recommended)
```bash
python -m venv .venv
# On Windows:
.venv\Scripts\Activate.ps1
# On macOS/Linux:
source .venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
pip install streamlit  # Ensure streamlit is installed
```

---

## 🎮 How to Use

1. **Launch the Application**:
   ```bash
   streamlit run webapp.py
   ```
2. **Upload Files**: Drag and drop your Gamma-exported PDFs or PPTXs into the "Studio" upload zone.
3. **Process**: Click "🚀 Process All Files" to start the automated cleaning sequence.
4. **Download**: Once finished, your high-quality, watermark-free files will be available for instant download.

---

## 📝 Technical Notes

- **Detection Logic**: The tool uses a combination of coordinate-based heuristics and hyperlink metadata analysis. It specifically targets elements in the lower-right margin that link to the `gamma.app` domain.
- **Master Clean**: For PowerPoint, the tool cleans the `Slide Layouts` and `Slide Masters`, ensuring that even brand-new slides added later remain watermark-free.

---

## ⚠️ Disclaimer

This tool is created for educational and personal use. I am not affiliated with Gamma. If you enjoy using Gamma's services for professional or commercial purposes, please consider upgrading to their paid tier to support the creators and remove watermarks natively.

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request or open an issue if you encounter any bugs or have feature suggestions.

---
*Created with ❤️ for the community.*
