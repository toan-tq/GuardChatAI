"""
Admin API endpoints - Document management
Requires Basic Authentication
"""

import os
import secrets
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from backend.config import (
    ADMIN_USERNAME,
    ADMIN_PASSWORD,
    DOCUMENTS_DIR,
    PDF_FOLDER,
    TEXT_FOLDER,
    IMAGE_FOLDER,
)
from backend.services.indexing import get_indexing_service

router = APIRouter()
security = HTTPBasic()


def verify_admin(credentials: HTTPBasicCredentials = Depends(security)):
    """Verify admin credentials using HTTP Basic Auth"""
    correct_username = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
    correct_password = secrets.compare_digest(credentials.password, ADMIN_PASSWORD)

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@router.get("/files")
async def list_files(username: str = Depends(verify_admin)):
    """
    List all files in documents folder
    Returns: {pdfs: [...], texts: [...], images: [...]}
    """
    try:
        pdfs = []
        texts = []
        images = []

        # List PDFs
        if PDF_FOLDER.exists():
            for file in PDF_FOLDER.iterdir():
                if file.is_file() and file.suffix.lower() == '.pdf':
                    pdfs.append({
                        "name": file.name,
                        "size": file.stat().st_size,
                        "modified": file.stat().st_mtime,
                    })

        # List Text files
        if TEXT_FOLDER.exists():
            for file in TEXT_FOLDER.iterdir():
                if file.is_file() and file.suffix.lower() == '.txt':
                    texts.append({
                        "name": file.name,
                        "size": file.stat().st_size,
                        "modified": file.stat().st_mtime,
                    })

        # List Image files
        if IMAGE_FOLDER.exists():
            image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
            for file in IMAGE_FOLDER.iterdir():
                if file.is_file() and file.suffix.lower() in image_extensions:
                    images.append({
                        "name": file.name,
                        "size": file.stat().st_size,
                        "modified": file.stat().st_mtime,
                    })

        return {
            "pdfs": sorted(pdfs, key=lambda x: x['modified'], reverse=True),
            "texts": sorted(texts, key=lambda x: x['modified'], reverse=True),
            "images": sorted(images, key=lambda x: x['modified'], reverse=True),
            "total": len(pdfs) + len(texts) + len(images)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    file_type: str = Form("pdf"),
    vision_prompt: Optional[str] = Form(None),
    username: str = Depends(verify_admin)
):
    """
    Upload a file to documents folder

    Args:
        file: File to upload
        file_type: "pdf", "text", or "image"
        vision_prompt: Optional custom prompt for image analysis (only used for images)
        username: Admin username from auth
    """
    try:
        # Validate file type
        if file_type not in ["pdf", "text", "image"]:
            raise HTTPException(status_code=400, detail="file_type must be 'pdf', 'text', or 'image'")

        # Determine target folder
        if file_type == "pdf":
            target_folder = PDF_FOLDER
            allowed_ext = ['.pdf']
        elif file_type == "text":
            target_folder = TEXT_FOLDER
            allowed_ext = ['.txt']
        else:  # image
            target_folder = IMAGE_FOLDER
            allowed_ext = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']

        # Ensure folder exists
        target_folder.mkdir(parents=True, exist_ok=True)

        # Check file extension
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in allowed_ext:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file extension. Allowed: {', '.join(allowed_ext)}"
            )

        # Save file
        file_path = target_folder / file.filename

        # Check if file already exists
        if file_path.exists():
            raise HTTPException(
                status_code=400,
                detail=f"File '{file.filename}' already exists. Delete it first or rename."
            )

        # Write file
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)

        # Index the new file
        indexing_service = get_indexing_service()
        # Pass vision_prompt only for images
        chunks = await indexing_service.index_file(
            file_path,
            vision_prompt=vision_prompt if file_type == "image" else None
        )

        return {
            "success": True,
            "filename": file.filename,
            "size": len(contents),
            "type": file_type,
            "chunks_indexed": chunks,
            "message": f"File uploaded and indexed successfully ({chunks} chunks)"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.delete("/files/{file_type}/{filename}")
async def delete_file(
    file_type: str,
    filename: str,
    username: str = Depends(verify_admin)
):
    """
    Delete a file from documents folder
    file_type: "pdf", "text", or "image"
    """
    try:
        # Validate file type
        if file_type not in ["pdf", "text", "image"]:
            raise HTTPException(status_code=400, detail="file_type must be 'pdf', 'text', or 'image'")

        # Determine target folder
        if file_type == "pdf":
            target_folder = PDF_FOLDER
        elif file_type == "text":
            target_folder = TEXT_FOLDER
        else:  # image
            target_folder = IMAGE_FOLDER

        file_path = target_folder / filename

        # Check if file exists
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"File '{filename}' not found")

        # Delete file
        file_path.unlink()

        return {
            "success": True,
            "filename": filename,
            "type": file_type,
            "message": f"File deleted successfully. Run reindex to update search."
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete failed: {str(e)}")


@router.post("/reindex")
async def reindex_all(username: str = Depends(verify_admin)):
    """
    Re-index all documents in pdfs/ and texts/ folders
    This will rebuild the entire ChromaDB collection
    """
    try:
        indexing_service = get_indexing_service()

        # Force reindex all
        stats = await indexing_service.index_all_documents(force=True)

        return {
            "success": True,
            "message": "Reindexing complete",
            "stats": stats
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reindex failed: {str(e)}")


@router.get("/stats")
async def get_stats(username: str = Depends(verify_admin)):
    """Get statistics about indexed documents"""
    try:
        from backend.services.vectordb import get_vectordb_service

        vectordb = get_vectordb_service()
        info = vectordb.get_documents_info()

        return {
            "total_documents": info["total_documents"],
            "total_chunks": info["total_chunks"],
            "documents": info["documents"]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
