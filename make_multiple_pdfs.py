import fitz

def create_pdf(filename, text):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((100, 100), text)
    doc.save(filename)
    print(f"Created {filename}")

if __name__ == "__main__":
    create_pdf("test_file_1.pdf", "File 1 content")
    create_pdf("test_file_2.pdf", "File 2 content")
