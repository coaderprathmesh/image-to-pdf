from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from typing import List
from pathlib import Path
from PIL import Image
import io
import uuid
import os
from datetime import datetime, timedelta

APP_TITLE = "Image to PDF Converter"
BASE_DIR = Path(__file__).parent.resolve()
GENERATED_DIR = BASE_DIR / "generated"
STATIC_DIR = BASE_DIR / "static"

# Ensure directories exist
GENERATED_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title=APP_TITLE)

# Mount static assets at /static and serve index.html at root
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/")
async def serve_index():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=500, detail="UI not found.")
    return FileResponse(str(index_path), media_type="text/html")


def _cleanup_old_pdfs(max_age_hours: int = 6) -> None:
    """Delete generated PDFs older than max_age_hours to keep folder clean."""
    cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
    for pdf in GENERATED_DIR.glob("*.pdf"):
        try:
            mtime = datetime.utcfromtimestamp(pdf.stat().st_mtime)
            if mtime < cutoff:
                pdf.unlink(missing_ok=True)
        except Exception:
            # Best-effort cleanup; ignore errors
            pass


@app.post("/api/convert")
async def convert_images_to_pdf(files: List[UploadFile] = File(...)):
    """
    Convert a list of uploaded images into a single PDF while preserving the
    order they are received (matches selection order from the browser).
    Returns a JSON object with a downloadable URL.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")

    # Read and load images in the exact order received
    pil_images: List[Image.Image] = []
    for idx, f in enumerate(files, start=1):
        try:
            content = await f.read()
            if not content:
                raise ValueError("Empty file content")
            img = Image.open(io.BytesIO(content))
            # Ensure convert to RGB for PDF compatibility
            if img.mode in ("RGBA", "P", "LA"):
                img = img.convert("RGB")
            elif img.mode != "RGB":
                img = img.convert("RGB")
            pil_images.append(img)
        except Exception:
            # Close any opened images before raising
            for im in pil_images:
                try:
                    im.close()
                except Exception:
                    pass
            raise HTTPException(status_code=400, detail=f"File #{idx} is not a valid image or could not be processed.")

    # Generate unique filename for the PDF
    file_id = uuid.uuid4().hex
    pdf_path = GENERATED_DIR / f"{file_id}.pdf"

    try:
        first, rest = pil_images[0], pil_images[1:]
        first.save(str(pdf_path), format="PDF", save_all=True, append_images=rest)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to create PDF. Please try different images.")
    finally:
        # Close images to free resources
        for im in pil_images:
            try:
                im.close()
            except Exception:
                pass

    # Light cleanup of old files (best effort; non-blocking)
    try:
        _cleanup_old_pdfs()
    except Exception:
        pass

    return JSONResponse({
        "id": file_id,
        "download_url": f"/download/{file_id}",
        "message": "PDF created successfully.",
    })


@app.get("/download/{file_id}")
async def download_pdf(file_id: str):
    """Provide the generated PDF as a downloadable file."""
    # Basic validation on id
    if not file_id or any(ch in file_id for ch in ("/", "\\", ".")):
        raise HTTPException(status_code=400, detail="Invalid file id.")

    pdf_path = GENERATED_DIR / f"{file_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="File not found or expired.")

    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename="images-to-pdf.pdf",
    )
