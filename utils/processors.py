"""Document processing logic for PDF and PPTX files."""

import logging
from typing import Dict, Any

from processors.pdf.detector import WatermarkDetector
from processors.pdf.remover import WatermarkRemover
from processors.pptx.detector import PPTXWatermarkDetector
from processors.pptx.remover import PPTXWatermarkRemover
from utils import error_codes

logger = logging.getLogger(__name__)


def _classify_pdf_error(message: str) -> str:
    """Best-effort classification of PDF-related errors into stable codes."""
    msg = (message or "").lower()

    # Common phrases for encrypted / permission-protected PDFs
    encrypted_markers = [
        "encrypted",
        "password",
        "permission",
        "not permitted",
        "cannot decrypt",
    ]
    if any(m in msg for m in encrypted_markers):
        return error_codes.PDF_ENCRYPTED

    # Fallback for corrupt/invalid content
    corrupt_markers = [
        "cannot open",
        "cannot read",
        "broken xref",
        "xref",
        "corrupt",
        "invalid pdf",
        "format error",
    ]
    if any(m in msg for m in corrupt_markers):
        return error_codes.PDF_CORRUPTED

    write_markers = ["write", "permission denied", "disk full", "no space"]
    if any(m in msg for m in write_markers):
        return error_codes.WRITE_ERROR

    return error_codes.UNKNOWN_ERROR


def _classify_pptx_error(message: str) -> str:
    """Best-effort classification of PPTX-related errors into stable codes."""
    msg = (message or "").lower()

    corrupt_markers = [
        "zipfile",
        "bad zip file",
        "cannot open",
        "corrupt",
        "invalid",
        "pptx",
    ]
    if any(m in msg for m in corrupt_markers):
        return error_codes.PPTX_CORRUPTED

    write_markers = ["write", "permission denied", "disk full", "no space"]
    if any(m in msg for m in write_markers):
        return error_codes.WRITE_ERROR

    return error_codes.UNKNOWN_ERROR


class PDFProcessor:
    """Handles PDF watermark detection and removal."""

    def __init__(self):
        self.detector = WatermarkDetector()
        self.remover = WatermarkRemover()

    def process(
        self,
        upload_path: str,
        output_path: str,
        filename: str,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        Process PDF file for watermark detection and removal.

        Returns dict with 'success', 'message', 'has_watermark', and optionally 'stats'.
        """
        logger.info(f"Processing PDF file: {filename}")

        elements_to_remove, error = self.detector.identify_watermarks(
            upload_path, progress_callback=progress_callback
        )

        if error:
            logger.error(f"PDF detection error for {filename}: {error}")
            return {
                "success": False,
                "error": error,
                "code": _classify_pdf_error(error),
            }

        if elements_to_remove:
            logger.info("Removing watermarks from PDF...")
            try:
                    self.remover.clean_pdf_from_target_domain(
                        upload_path, output_path, progress_callback=progress_callback
                    )
            except Exception as exc:  # noqa: BLE001 - we normalize into error codes
                msg = str(exc)
                logger.exception(f"Error removing watermarks from PDF {filename}: {msg}")
                return {
                    "success": False,
                    "error": msg,
                    "code": _classify_pdf_error(msg),
                }
            total_removed = images_removed + links_removed

            return {
                "success": True,
                "has_watermark": True,
                "message": (
                    f"Processing finished! Removed {total_removed} elements "
                    f"(images: {images_removed}, links: {links_removed})."
                ),
                "stats": {
                    "images_removed": images_removed,
                    "links_removed": links_removed,
                    "total_removed": total_removed,
                    # Page count can be enriched later without breaking API
                },
            }
        else:
            return {
                "success": True,
                "has_watermark": False,
                "message": "Gamma.app watermarks not found in PDF.",
                "stats": {},
            }


class PPTXProcessor:
    """Handles PPTX watermark detection and removal."""

    def __init__(self):
        self.detector = PPTXWatermarkDetector()
        self.remover = PPTXWatermarkRemover()

    def process(
        self,
        upload_path: str,
        output_path: str,
        filename: str,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        Process PPTX file for watermark detection and removal.

        Returns dict with 'success', 'message', 'has_watermark', and optionally 'stats'.
        """
        logger.info(f"Processing PPTX file: {filename}")

        try:
            watermark_results = self.detector.detect_watermarks(
                upload_path, progress_callback=progress_callback
            )
        except Exception as exc:  # noqa: BLE001 - we normalize into error codes
            msg = str(exc)
            logger.exception(f"PPTX detection error for {filename}: {msg}")
            return {
                "success": False,
                "error": msg,
                "code": _classify_pptx_error(msg),
            }
        watermarks_found = [r for r in watermark_results if r["is_watermark"]]
        watermark_count = len(watermarks_found)

        logger.info(f"Detected {watermark_count} watermarks in PPTX")

        if watermark_count > 0:
            logger.info("Removing watermarks from PPTX...")
            result = self.remover.remove_watermarks(
                upload_path, output_path, progress_callback=progress_callback
            )

            if not result["success"]:
                error_msg = result.get("error") or "Unknown PPTX processing error"
                logger.error(
                    f"PPTX removal error for {filename}: {error_msg}",
                )
                return {
                    "success": False,
                    "error": error_msg,
                    "code": _classify_pptx_error(error_msg),
                }

            return {
                "success": True,
                "has_watermark": True,
                "message": (
                    f"Processing finished! Removed {result['watermarks_removed']} watermarks "
                    f"from {result['layouts_cleaned']} layouts."
                ),
                "stats": {
                    "watermarks_removed": result["watermarks_removed"],
                    "layouts_cleaned": result["layouts_cleaned"],
                },
            }
        else:
            return {
                "success": True,
                "has_watermark": False,
                "message": "Gamma.app watermarks not found in PowerPoint file.",
                "stats": {},
            }
