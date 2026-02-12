import fitz

def create_pdf(filename="test_multipage.pdf", pages=5):
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((100, 100), f"This is page {i+1} for UI testing.")
    doc.save(filename)
    print(f"Created {filename}")

if __name__ == "__main__":
    create_pdf()
