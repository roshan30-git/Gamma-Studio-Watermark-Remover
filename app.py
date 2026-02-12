import os
import tempfile
import logging
import json
import asyncio
import fitz
from pptx import Presentation
from fastapi import FastAPI, File, UploadFile, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from werkzeug.utils import secure_filename

from utils.file_helpers import allowed_file, get_file_extension
from utils.processors import PDFProcessor, PPTXProcessor
from utils import error_codes

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create necessary directories
UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "outputs"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app = FastAPI(title="Gamma AI Watermark Remover", version="2.3.0")

templates = Jinja2Templates(directory="templates")

# Initialize processors
pdf_processor = PDFProcessor()
pptx_processor = PPTXProcessor()


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/file_info")
async def get_file_info(file: UploadFile = File(...)):
    """Extract metadata (page count) from file before processing."""
    if not file.filename:
        return {"error": "No file selected"}

    original_extension = get_file_extension(file.filename)
    if not original_extension:
        return {"error": "Invalid file extension"}

    # Save to temp file to read headers
    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{original_extension}") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp.flush()
        tmp_path = tmp.name

    try:
        page_count = 0
        file_type = "unknown"

        if original_extension == "pdf":
            file_type = "pdf"
            with fitz.open(tmp_path) as doc:
                page_count = len(doc)
        elif original_extension == "pptx":
            file_type = "pptx"
            prs = Presentation(tmp_path)
            # Count slides
            page_count = len(prs.slides)
            # Should we count masters? For UX "slides" is more relevant for total length,
            # but processor works on masters+layouts.
            # Let's just return slide count for display.
            # Processor reports progress on (masters + layouts), so the progress bar
            # might jump or we need to align.
            # Actually, processor usage:
            # PDF: iterations = pages.
            # PPTX: iterations = masters + layouts. This is > slides.
            # For the UI, we just need "Loading info..." -> "14 pages".
            # The progress bar will just show % based on SSE total.
            
        return {
            "filename": file.filename,
            "file_type": file_type,
            "page_count": page_count,
            "file_size": len(content)
        }
    except Exception as e:
        logger.error(f"Error getting file info: {e}")
        return {"error": str(e)}
    finally:
        try:
            os.unlink(tmp_path)
        except:
            pass


@app.post("/remove_watermark_stream")
async def remove_watermark_stream(request: Request, file: UploadFile = File(...)):
    """
    Stream progress of watermark removal using Server-Sent Events (SSE).
    """
    if not file.filename:
        return {"error": "No file selected"}

    filename = secure_filename(file.filename)
    original_extension = get_file_extension(file.filename)
    if not original_extension: # Fallback to original if secure filename fails
         filename = f"file.{get_file_extension(file.filename)}" # simplified retry
    
    # Restore extension logic from remove_watermark if needed, but keeping it simple first
    # Copying the specific UUID logic from remove_watermark for robustness:
    if not get_file_extension(filename) and original_extension:
        import uuid
        filename = f"{uuid.uuid4().hex[:8]}.{original_extension}"
    
    file_extension = get_file_extension(filename)

    # Save temp file
    fd, upload_path = tempfile.mkstemp(suffix=f".{file_extension}")
    os.close(fd)
    
    try:
        with open(upload_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        os.unlink(upload_path)
        return {"error": f"Failed to save file: {e}"}

    if filename.startswith("processed_"):
        output_filename = filename
    else:
        output_filename = f"processed_{filename}"
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)

    # select processor
    processor = None
    if file_extension == "pdf":
        processor = pdf_processor
    elif file_extension == "pptx":
        processor = pptx_processor
    
    if not processor:
        os.unlink(upload_path)
        return {"error": "Unsupported file type"}

    async def event_generator():
        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def progress_callback(step, current, total):
            message = json.dumps({
                "step": step,
                "current": current,
                "total": total
            })
            loop.call_soon_threadsafe(queue.put_nowait, message)

        # Run processing in thread
        future = loop.run_in_executor(
            None, 
            processor.process, 
            upload_path, 
            output_path, 
            filename, 
            progress_callback
        )

        while not future.done():
            try:
                data = await asyncio.wait_for(queue.get(), timeout=0.1)
                yield f"data: {data}\n\n"
            except asyncio.TimeoutError:
                continue
        
        # Flush queue
        while not queue.empty():
            data = queue.get_nowait()
            yield f"data: {data}\n\n"

        # Check result
        try:
            result = await future
            if result.get("success", False):
                # Verify file actually exists and has content
                if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                     yield f"data: {json.dumps({'result': result, 'download_url': f'/download/{output_filename}'})}\n\n"
                else:
                     error_msg = "Processing completed but output file is missing or empty."
                     logger.error(f"Integrity check failed for {output_filename}")
                     yield f"data: {json.dumps({'error': error_msg, 'code': 'FILE_INTEGRITY_ERROR'})}\n\n"
            else:
                # Processing failed despite no exception raised
                error_msg = result.get("error", "Unknown processing error")
                error_code = result.get("code", "UNKNOWN")
                logger.error(f"Processing failed for {filename}: {error_msg} (Code: {error_code})")
                yield f"data: {json.dumps({'error': error_msg, 'code': error_code})}\n\n"
        except Exception as e:
            logger.error(f"Streaming process error: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

        # Cleanup upload path
        try:
            os.unlink(upload_path)
        except:
            pass

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/remove_watermark")
async def remove_watermark(request: Request, pdf_file: UploadFile = File(...)):
    """
    Remove watermarks from PDF or PPTX files.
    The parameter is named 'pdf_file' for backward compatibility with the form.
    """
    if not pdf_file.filename:
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error_message": "No file selected. Please choose a PDF or PPTX file.",
            },
        )

    if not allowed_file(pdf_file.filename):
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error_message": "Invalid file type. Please upload a PDF or PowerPoint (.pptx) file.",
            },
        )

    # Extract extension before secure_filename to handle Unicode filenames
    original_extension = get_file_extension(pdf_file.filename)
    filename = secure_filename(pdf_file.filename)

    # If secure_filename stripped the extension (e.g., Cyrillic names), restore it
    if not get_file_extension(filename) and original_extension:
        # Generate a safe filename with preserved extension
        import uuid

        filename = f"{uuid.uuid4().hex[:8]}.{original_extension}"

    file_extension = get_file_extension(filename)

    logger.info(
        f"Processing file: {filename} (original: {pdf_file.filename}, type: {file_extension})"
    )

    # Additional validation: ensure we have a valid extension
    if not file_extension:
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error_message": "Invalid file name. Please upload a file with a proper extension (.pdf or .pptx).",
            },
        )

    # Create temp file with appropriate extension
    with tempfile.NamedTemporaryFile(
        delete=False, suffix=f".{file_extension}"
    ) as temp_input:
        upload_path = temp_input.name

        try:
            content = await pdf_file.read()
            temp_input.write(content)
            temp_input.flush()

            # Dispatch to appropriate handler based on file type
            if file_extension == "pdf":
                return await _process_pdf(request, upload_path, filename)
            elif file_extension == "pptx":
                return await _process_pptx(request, upload_path, filename)
            else:
                return templates.TemplateResponse(
                    "index.html",
                    {
                        "request": request,
                        "error_message": f"Unsupported file type: {file_extension}",
                    },
                )

        except Exception as e:
            logger.error(f"Error processing file: {str(e)}")
            return templates.TemplateResponse(
                "index.html",
                {
                    "request": request,
                    "error_message": f"Error processing file: {str(e)}",
                },
            )

        finally:
            try:
                os.unlink(upload_path)
            except Exception:
                pass


async def _process_pdf(request: Request, upload_path: str, filename: str):
    """Process a PDF file for watermark removal."""
    output_filename = f"processed_{filename}"
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)

    result = pdf_processor.process(upload_path, output_path, filename)

    if not result["success"]:
        error_code = result.get("code", error_codes.UNKNOWN_ERROR)
        logger.warning(
            f"PDF processing failed for {filename} with code {error_code}: {result.get('error')}"
        )
        # Map internal codes to friendly, non-technical messages
        if error_code == error_codes.PDF_ENCRYPTED:
            message = "This PDF is encrypted/password-protected and cannot be processed. Please provide an unprotected copy."
        elif error_code == error_codes.PDF_CORRUPTED:
            message = "The PDF appears to be corrupted or invalid and could not be processed."
        elif error_code == error_codes.WRITE_ERROR:
            message = "The processed file could not be saved. Please check available disk space and permissions, then try again."
        else:
            message = "Something went wrong while processing your PDF. Please try again or try a different file."

        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error_message": message},
            status_code=400,
        )

    template_data = {
        "request": request,
        "success_message": result["message"],
    }

    if result["has_watermark"]:
        template_data["download_filename"] = output_filename
        template_data["file_type"] = "pdf"
        template_data["output_filename"] = output_filename

    return templates.TemplateResponse("index.html", template_data)


async def _process_pptx(request: Request, upload_path: str, filename: str):
    """Process a PPTX file for watermark removal."""
    output_filename = f"processed_{filename}"
    output_path = os.path.join(OUTPUT_FOLDER, output_filename)

    result = pptx_processor.process(upload_path, output_path, filename)

    if not result["success"]:
        error_code = result.get("code", error_codes.UNKNOWN_ERROR)
        logger.warning(
            f"PPTX processing failed for {filename} with code {error_code}: {result.get('error')}"
        )

        if error_code == error_codes.PPTX_CORRUPTED:
            message = "The PowerPoint file appears to be corrupted or invalid and could not be processed."
        elif error_code == error_codes.WRITE_ERROR:
            message = "The processed PowerPoint file could not be saved. Please check available disk space and permissions, then try again."
        else:
            message = "Something went wrong while processing your PowerPoint file. Please try again or try a different file."

        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error_message": message},
            status_code=400,
        )

    template_data = {
        "request": request,
        "success_message": result["message"],
    }

    if result["has_watermark"]:
        template_data["download_filename"] = output_filename
        template_data["file_type"] = "pptx"
        template_data["output_filename"] = output_filename

    return templates.TemplateResponse("index.html", template_data)


# ===========================
# DOWNLOAD ENDPOINT
# ===========================
@app.get("/download/{filename}")
async def download_processed_file(filename: str):
    from fastapi.responses import FileResponse

    file_path = os.path.join(OUTPUT_FOLDER, filename)

    if not os.path.exists(file_path):
        return {"error": "File not found."}

    # Determine MIME type based on file extension
    from utils.file_helpers import get_mime_type

    file_extension = get_file_extension(filename)
    mime_type = get_mime_type(file_extension)

    return FileResponse(file_path, media_type=mime_type, filename=filename)


# ===========================
# ERROR HANDLERS
# ===========================
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error_message": "Page not found."},
            status_code=404,
        )
    logger.exception(f"HTTP error while handling request: {exc.detail}")
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "error_message": "Something went wrong while handling your request. Please try again.",
        },
        status_code=exc.status_code,
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error while processing request: {str(exc)}")
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "error_message": "An unexpected error occurred while processing your file. Please try again.",
        },
        status_code=500,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="localhost", port=8999)
