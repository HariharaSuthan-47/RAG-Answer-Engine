
from pypdf import PdfReader

# Open PDF
reader = PdfReader("college_details.pdf")

# Total pages
print("Total Pages:", len(reader.pages))

# Extract text
for i, page in enumerate(reader.pages):
    print(f"\n--- Page {i + 1} ---")

    text = page.extract_text()

    print(text)
