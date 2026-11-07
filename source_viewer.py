"""Separate source reader: no model setup, remote fetch or automatic download."""
from pathlib import Path
from urllib.parse import quote
import streamlit as st
from ingest import SUPPORTED_EXTENSIONS, read_document


def document_url(filename: str) -> str:
    return '?source=' + quote(filename, safe='')


def original_path(root: Path, filename: str) -> Path:
    root = Path(root).resolve()
    if not filename or Path(filename).name != filename or '/' in filename or '\\' in filename:
        raise ValueError('Choose a document from your library.')
    path = root / filename
    if path.is_symlink() or path.resolve().parent != root or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ValueError('Choose a supported document inside your library.')
    if not path.is_file():
        raise ValueError('This original was moved or removed. Open Library to find its current name. Saved answer passages remain available.')
    return path


def show_source(root: Path, filename: str):
    st.title('Source document')
    st.link_button('Open Space', './')
    try:
        path = original_path(root, filename)
        st.subheader(path.name)
        st.caption('Read the extracted original text here. Downloading starts only when you click Download original.')
        text = read_document(path)
        st.text_area('Original document text', value=text[:200_000], height=600, disabled=True)
        if len(text) > 200_000:
            st.caption('Preview limited to 200,000 characters. Download the original for the complete file.')
        def download():
            return original_path(root, filename).read_bytes()
        st.download_button('Download original', data=download, file_name=path.name, on_click='ignore')
    except (ValueError, OSError) as exc:
        st.error(str(exc) if isinstance(exc, ValueError) else 'The original could not be read. Check it in Library.')
