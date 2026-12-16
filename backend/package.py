from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

def build_package(files: dict[str, str]) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
        archive.writestr("requirements.txt", "requests>=2.31,<3\n")
    return buffer.getvalue()
