"""
GuardChat AI - Document Indexing Service
Processes PDFs and Text files, creates embeddings, and stores in ChromaDB
"""

import os
import hashlib
from typing import List, Dict, Tuple
from pathlib import Path
from datetime import datetime

from backend.config import (
    PDF_FOLDER, TEXT_FOLDER, IMAGE_FOLDER,
    CHUNK_SIZE, CHUNK_OVERLAP, MIN_CHUNK_SIZE, SPLIT_SENTENCES,
    PDF_VISION_PROMPT
)
from backend.services.embedding import get_embedding_service
from backend.services.vectordb import get_vectordb_service
from backend.services.vision import get_vision_service


class IndexingService:
    """Service để index documents vào ChromaDB."""

    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.vectordb_service = get_vectordb_service()
        self.vision_service = get_vision_service()

    def get_file_hash(self, file_path: str) -> str:
        """Generate SHA256 hash for a file."""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    async def read_pdf(self, pdf_path: str) -> Tuple[str, dict, list]:
        """Read and extract text from a PDF file with metadata.

        For pages containing images, uses vision model to extract
        visual content (formulas, diagrams, charts, etc.).
        """
        try:
            import pypdf

            with open(pdf_path, 'rb') as file:
                pdf_reader = pypdf.PdfReader(file)

                # Detect which pages have images
                pages_with_images = []
                for i, page in enumerate(pdf_reader.pages):
                    if page.images:
                        pages_with_images.append(i)

                # If any pages have images, unload text LLM once before processing
                if pages_with_images:
                    print(f"    [IMG] Found images on {len(pages_with_images)} page(s): {[p+1 for p in pages_with_images]}")
                    await self.vision_service.unload_text_llm()

                text = ""
                page_char_positions = [0]

                for i, page in enumerate(pdf_reader.pages):
                    page_text = page.extract_text() or ""

                    # If page has images, use vision model to extract visual content
                    if i in pages_with_images:
                        vision_text = await self._extract_page_vision(pdf_path, i, page_text)
                        if vision_text:
                            page_text = page_text + "\n\n[Visual content from page]\n" + vision_text

                    page_text += "\n"
                    text += page_text
                    page_char_positions.append(len(text))

                # Unload vision model after processing all pages
                if pages_with_images:
                    self.vision_service.unload_vision_model()

                metadata = {
                    "total_pages": len(pdf_reader.pages),
                    "creation_date": None,
                    "modification_date": None
                }

                if pdf_reader.metadata:
                    if pdf_reader.metadata.get('/CreationDate'):
                        try:
                            date_str = pdf_reader.metadata['/CreationDate']
                            if date_str.startswith('D:'):
                                date_str = date_str[2:16]
                                metadata["creation_date"] = datetime.strptime(
                                    date_str[:8], '%Y%m%d'
                                ).strftime('%Y-%m-%d')
                        except:
                            pass

                return text, metadata, page_char_positions

        except ImportError:
            raise ImportError("Please install pypdf and pdf2image: pip install pypdf pdf2image")

    async def _extract_page_vision(self, pdf_path: str, page_index: int, page_text: str) -> str:
        """Render a PDF page as image and extract visual content via vision model."""
        import tempfile
        try:
            from pdf2image import convert_from_path

            page_num = page_index + 1
            print(f"    [VISION] Extracting page {page_num}...")

            # Render single page to image
            images = convert_from_path(
                pdf_path,
                first_page=page_num,
                last_page=page_num,
                dpi=200
            )

            if not images:
                return ""

            # Save to temp file
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                images[0].save(tmp, format="PNG")
                tmp_path = tmp.name

            try:
                # Build prompt with already-extracted text
                prompt = PDF_VISION_PROMPT.format(page_text=page_text.strip() or "(no text extracted)")

                # Keep vision model alive for subsequent pages
                result = self.vision_service.analyze_image(
                    tmp_path,
                    custom_prompt=prompt,
                    keep_alive="5m",
                    block_chat=False
                )

                if result['success']:
                    print(f"    OK: Page {page_num}: extracted {len(result['description'])} chars of visual content")
                    return result['description']
                else:
                    print(f"    [WARN] Page {page_num} vision failed: {result.get('error')}")
                    return ""
            finally:
                os.unlink(tmp_path)

        except ImportError:
            print("    [WARN] pdf2image not installed, skipping vision extraction")
            return ""
        except Exception as e:
            print(f"    [WARN] Vision extraction failed for page {page_index + 1}: {e}")
            return ""

    def read_text_file(self, text_path: str) -> Tuple[str, dict, list]:
        """Read text file with metadata."""
        with open(text_path, 'r', encoding='utf-8') as f:
            text = f.read()

        lines = text.split('\n')
        line_char_positions = [0]
        current_pos = 0
        for line in lines:
            current_pos += len(line) + 1
            line_char_positions.append(current_pos)

        file_stat = os.stat(text_path)
        metadata = {
            "total_lines": len(lines),
            "file_size": file_stat.st_size,
            "modification_date": datetime.fromtimestamp(file_stat.st_mtime).strftime('%Y-%m-%d'),
            "creation_date": None
        }

        return text, metadata, line_char_positions

    def create_chunks(self, text: str, char_positions: list) -> List[Tuple[str, int]]:
        """Split text into overlapping chunks with position tracking."""
        chunks = []
        start = 0
        text_length = len(text)

        def get_position(char_pos: int) -> int:
            for i in range(len(char_positions) - 1):
                if char_positions[i] <= char_pos < char_positions[i + 1]:
                    return i + 1
            return len(char_positions) - 1

        while start < text_length:
            end = start + CHUNK_SIZE

            if SPLIT_SENTENCES and end < text_length:
                search_start = max(start, end - 100)
                search_end = min(text_length, end + 100)
                search_text = text[search_start:search_end]

                for delimiter in ['. ', '.\n', '! ', '!\n', '? ', '?\n', '\n\n']:
                    last_pos = search_text.rfind(delimiter)
                    if last_pos != -1:
                        end = search_start + last_pos + len(delimiter)
                        break

            chunk = text[start:end].strip()

            if len(chunk) >= MIN_CHUNK_SIZE:
                pos_num = get_position(start)
                chunks.append((chunk, pos_num))

            start = end - CHUNK_OVERLAP

            if start <= end - CHUNK_SIZE + CHUNK_OVERLAP:
                start = end

        return chunks

    async def process_pdf(self, pdf_path: str) -> int:
        """Process a single PDF file."""
        file_hash = self.get_file_hash(pdf_path)
        file_name = os.path.basename(pdf_path)

        if self.vectordb_service.document_exists(file_hash):
            print(f"  OK: Skip {file_name} - already indexed")
            return 0

        print(f"  [PDF] Indexing {file_name}...")

        text, pdf_metadata, page_char_positions = await self.read_pdf(pdf_path)
        chunks = self.create_chunks(text, page_char_positions)

        # Batch generate embeddings (10-50x faster than sequential)
        chunk_texts = [chunk[0] for chunk in chunks]
        embeddings = self.embedding_service.get_embeddings_batch(chunk_texts, is_query=False)

        # Build metadata for all chunks
        ids = []
        documents = []
        metadatas = []

        for i, ((chunk_text, page_num), embedding) in enumerate(zip(chunks, embeddings)):
            chunk_id = f"{file_hash}_{i}"

            metadata = {
                "file_name": file_name,
                "file_hash": file_hash,
                "chunk_index": i,
                "chunk_total": len(chunks),
                "page_number": page_num,
                "total_pages": pdf_metadata['total_pages'],
                "creation_date": pdf_metadata['creation_date'],
                "modification_date": pdf_metadata['modification_date'],
                "file_type": "pdf"
            }

            ids.append(chunk_id)
            documents.append(chunk_text)
            metadatas.append(metadata)

        self.vectordb_service.add_documents(ids, embeddings, documents, metadatas)
        print(f"    OK: {len(chunks)} chunks from {pdf_metadata['total_pages']} pages")
        return len(chunks)

    def process_text(self, text_path: str) -> int:
        """Process a single text file."""
        file_hash = self.get_file_hash(text_path)
        file_name = os.path.basename(text_path)

        if self.vectordb_service.document_exists(file_hash):
            print(f"  OK: Skip {file_name} - already indexed")
            return 0

        print(f"  [TXT] Indexing {file_name}...")

        text, text_metadata, line_char_positions = self.read_text_file(text_path)
        chunks = self.create_chunks(text, line_char_positions)

        # Batch generate embeddings (10-50x faster than sequential)
        chunk_texts = [chunk[0] for chunk in chunks]
        embeddings = self.embedding_service.get_embeddings_batch(chunk_texts, is_query=False)

        # Build metadata for all chunks
        ids = []
        documents = []
        metadatas = []

        for i, ((chunk_text, line_num), embedding) in enumerate(zip(chunks, embeddings)):
            chunk_id = f"{file_hash}_{i}"

            metadata = {
                "file_name": file_name,
                "file_hash": file_hash,
                "chunk_index": i,
                "chunk_total": len(chunks),
                "page_number": line_num,
                "total_pages": text_metadata['total_lines'],
                "creation_date": text_metadata['modification_date'],
                "modification_date": text_metadata['modification_date'],
                "file_type": "text"
            }

            ids.append(chunk_id)
            documents.append(chunk_text)
            metadatas.append(metadata)

        self.vectordb_service.add_documents(ids, embeddings, documents, metadatas)
        print(f"    OK: {len(chunks)} chunks from {text_metadata['total_lines']} lines")
        return len(chunks)

    async def generate_vision_text_from_image(self, image_path: str, vision_prompt: str = None) -> str:
        """
        Generate text description from image using vision model.
        Saves to texts/ folder as *_vision.txt file.
        DOES NOT INDEX - just generates the text file.

        Used for single image upload via admin API.

        Args:
            image_path: Path to the image file
            vision_prompt: Optional custom prompt for vision analysis

        Returns:
            Path to generated text file, or None if failed
        """
        from backend.services.state import get_state_manager

        file_name = os.path.basename(image_path)
        text_filename = Path(file_name).stem + "_vision.txt"
        text_path = TEXT_FOLDER / text_filename

        # Check if text file already exists (skip re-analysis)
        if text_path.exists():
            print(f"  OK: Skip {file_name} - text file already exists: {text_filename}")
            return str(text_path)

        print(f"  [IMG] Analyzing {file_name} with vision model...")
        if vision_prompt:
            print(f"    Using custom prompt: {vision_prompt[:80]}...")

        # Block chat during single image upload
        state_manager = get_state_manager()
        state_manager.start_image_analysis(file_name)

        try:
            # Unload text LLM first
            await self.vision_service.unload_text_llm()

            # Analyze image with Qwen3-VL (unload after done)
            result = self.vision_service.analyze_image(
                image_path,
                custom_prompt=vision_prompt,
                keep_alive=0,  # Unload immediately after single image
                block_chat=False  # Already blocked above
            )

            if not result['success']:
                print(f"    [ERROR] Vision analysis failed: {result['error']}")
                return None

            description = result['description']
            print(f"    OK: Extracted {len(description)} characters of description")
            print(f"\n{'='*70}")
            print(f"TEXT DESCRIPTION FROM VISION MODEL:")
            print(f"{'='*70}")
            print(description)
            print(f"{'='*70}\n")

            # Save text description to texts/ folder
            TEXT_FOLDER.mkdir(parents=True, exist_ok=True)

            with open(text_path, 'w', encoding='utf-8') as f:
                f.write(f"# Vision Analysis Result\n")
                f.write(f"# Source Image: images/{file_name}\n")
                f.write(f"# Model: {result.get('model', 'qwen3-vl:8b')}\n")
                f.write(f"# Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"# Prompt: {result.get('prompt_used', 'default')[:100]}...\n")
                f.write(f"\n{description}\n")

            print(f"    OK: Text saved to: texts/{text_filename}")
            return str(text_path)

        finally:
            # Always unblock chat
            state_manager.end_image_analysis()

    async def index_file(self, file_path: Path, vision_prompt: str = None) -> int:
        """
        Index a single file (PDF, TXT, or Image).

        For images: generates text file first, then indexes the text file.

        Args:
            file_path: Path to the file
            vision_prompt: Optional custom prompt for image analysis (only used for images)

        Returns:
            Number of chunks indexed.
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = file_path.suffix.lower()

        if ext == '.pdf':
            return await self.process_pdf(str(file_path))
        elif ext == '.txt':
            return self.process_text(str(file_path))
        elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']:
            # For images: generate text file first, then index the text file
            text_file_path = await self.generate_vision_text_from_image(str(file_path), vision_prompt=vision_prompt)
            if text_file_path:
                return self.process_text(text_file_path)
            else:
                return 0
        else:
            raise ValueError(f"Unsupported file type: {file_path.suffix}")

    async def index_all_documents(self, force: bool = False) -> Dict[str, int]:
        """
        Index all PDFs and text files.

        IMPORTANT FLOW:
        1. First: Generate vision text files from images (if not exists)
        2. Then: Index PDFs
        3. Finally: Index text files (including *_vision.txt)

        Args:
            force: If True, clear DB and reindex everything.
                   If False, skip already indexed documents.
        """
        stats = {
            "pdf_files": 0,
            "pdf_chunks": 0,
            "text_files": 0,
            "text_chunks": 0,
            "vision_texts_generated": 0,
            "skipped": 0
        }

        # Force reindex: clear database
        if force:
            print("\n[RESET] Force reindex: Clearing ChromaDB...")
            # Get all document IDs and delete them
            all_docs = self.vectordb_service.collection.get()
            if all_docs['ids']:
                self.vectordb_service.collection.delete(ids=all_docs['ids'])
            print("   OK: Database cleared")

        # STEP 1: Generate vision texts from images (SMART BATCH PROCESSING)
        print("\n" + "="*70)
        print("STEP 1: Scan images and generate vision text files")
        print("="*70)
        image_folder = Path(IMAGE_FOLDER)
        if image_folder.exists():
            image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.gif', '*.bmp', '*.webp']
            image_files = []
            for ext in image_extensions:
                image_files.extend(image_folder.glob(ext))
                # Also check uppercase
                image_files.extend(image_folder.glob(ext.upper()))

            if image_files:
                print(f"[IMG] Found {len(image_files)} image files")

                # SMART: Filter images that need processing (no text file yet)
                images_to_process = []
                for image_path in sorted(image_files):
                    text_filename = Path(image_path.name).stem + "_vision.txt"
                    text_path = TEXT_FOLDER / text_filename
                    if not text_path.exists():
                        images_to_process.append(image_path)
                    else:
                        print(f"  OK: Skip {image_path.name} - text file exists")

                if images_to_process:
                    print(f"\n[AI] Processing {len(images_to_process)} images with vision model...")
                    print("   (This will take 30-180s per image)")

                    # SMART: Unload text LLM before batch processing
                    from backend.services.state import get_state_manager
                    state_manager = get_state_manager()
                    state_manager.start_image_analysis("batch_processing")
                    await self.vision_service.unload_text_llm()

                    # Process all images (keep vision model in RAM)
                    for i, image_path in enumerate(images_to_process, 1):
                        try:
                            print(f"\n   [{i}/{len(images_to_process)}] {image_path.name}")

                            # Keep alive for all except last image
                            keep_alive = "5m" if i < len(images_to_process) else 0

                            result = self.vision_service.analyze_image(
                                str(image_path),
                                keep_alive=keep_alive,
                                block_chat=False  # Already blocked at batch level
                            )

                            if result['success']:
                                # Save to text file
                                text_filename = Path(image_path.name).stem + "_vision.txt"
                                text_path = TEXT_FOLDER / text_filename
                                TEXT_FOLDER.mkdir(parents=True, exist_ok=True)

                                with open(text_path, 'w', encoding='utf-8') as f:
                                    f.write(f"# Vision Analysis Result\n")
                                    f.write(f"# Source Image: images/{image_path.name}\n")
                                    f.write(f"# Model: {result.get('model', 'qwen3-vl:8b')}\n")
                                    f.write(f"# Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                                    f.write(f"# Prompt: {result.get('prompt_used', 'default')[:100]}...\n")
                                    f.write(f"\n{result['description']}\n")

                                print(f"   OK: Text saved: {text_filename}")
                                stats["vision_texts_generated"] += 1
                            else:
                                print(f"   [ERROR] Failed: {result.get('error')}")

                        except Exception as e:
                            print(f"   [ERROR] Error: {e}")

                    # Unblock chat after batch complete
                    state_manager.end_image_analysis()
                    print(f"\n   [OK] Batch complete: {stats['vision_texts_generated']} text files generated")
                else:
                    print("   OK: All images already have text files")
            else:
                print("  No image files found")
        else:
            print("  Images folder not found")

        # STEP 2: Index PDFs
        print("\n" + "="*70)
        print("STEP 2: Index PDF files")
        print("="*70)
        pdf_folder = Path(PDF_FOLDER)
        if pdf_folder.exists():
            pdf_files = list(pdf_folder.glob("*.pdf"))
            if pdf_files:
                print(f"[FOUND] Found {len(pdf_files)} PDF files")
                for pdf_path in sorted(pdf_files):
                    try:
                        chunks = await self.process_pdf(str(pdf_path))
                        if chunks > 0:
                            stats["pdf_files"] += 1
                            stats["pdf_chunks"] += chunks
                        else:
                            stats["skipped"] += 1
                    except Exception as e:
                        print(f"  [ERROR] Error {pdf_path.name}: {e}")
            else:
                print("  No PDF files found")
        else:
            print("  PDFs folder not found")

        # STEP 3: Index Text files (including *_vision.txt)
        print("\n" + "="*70)
        print("STEP 3: Index text files (including vision texts)")
        print("="*70)
        text_folder = Path(TEXT_FOLDER)
        if text_folder.exists():
            text_files = list(text_folder.glob("*.txt"))
            if text_files:
                print(f"[FOUND] Found {len(text_files)} text files")
                for text_path in sorted(text_files):
                    try:
                        chunks = self.process_text(str(text_path))
                        if chunks > 0:
                            stats["text_files"] += 1
                            stats["text_chunks"] += chunks
                        else:
                            stats["skipped"] += 1
                    except Exception as e:
                        print(f"  [ERROR] Error {text_path.name}: {e}")
            else:
                print("  No text files found")
        else:
            print("  Texts folder not found")

        return stats

    async def check_and_index(self) -> Dict[str, int]:
        """Check for new documents and index them. Called on server startup."""
        current_count = self.vectordb_service.count()

        # Count files that need indexing
        pdf_folder = Path(PDF_FOLDER)
        text_folder = Path(TEXT_FOLDER)
        image_folder = Path(IMAGE_FOLDER)

        pdf_files = list(pdf_folder.glob("*.pdf")) if pdf_folder.exists() else []
        text_files = list(text_folder.glob("*.txt")) if text_folder.exists() else []

        image_files = []
        if image_folder.exists():
            for ext in ['*.jpg', '*.jpeg', '*.png', '*.gif', '*.bmp', '*.webp']:
                image_files.extend(image_folder.glob(ext))

        total_files = len(pdf_files) + len(text_files) + len(image_files)

        if total_files == 0:
            print("[EMPTY] No documents found in pdfs/, texts/, or images/ folders")
            return {"status": "no_documents", "total_chunks": current_count}

        if current_count > 0:
            print(f"[DB] ChromaDB has {current_count} chunks indexed")

        # Index new documents
        stats = await self.index_all_documents()

        new_chunks = stats["pdf_chunks"] + stats["text_chunks"]
        if new_chunks > 0 or stats.get("vision_texts_generated", 0) > 0:
            print(f"\n[OK] Indexing complete")
            if stats.get("vision_texts_generated", 0) > 0:
                print(f"   Vision texts generated: {stats['vision_texts_generated']} files")
            print(f"   PDFs: {stats['pdf_files']} files, {stats['pdf_chunks']} chunks")
            print(f"   Texts: {stats['text_files']} files, {stats['text_chunks']} chunks")
            print(f"   Total chunks: {new_chunks}")
        else:
            print("[OK] All documents already indexed")

        return {
            "status": "ok",
            "new_chunks": new_chunks,
            "total_chunks": self.vectordb_service.count(),
            **stats
        }


# Global instance
indexing_service = None


def get_indexing_service() -> IndexingService:
    """Get or create singleton IndexingService."""
    global indexing_service
    if indexing_service is None:
        indexing_service = IndexingService()
    return indexing_service
