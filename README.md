# AI Document Comparison Assistant

A beginner-friendly Streamlit project for comparing two text-based PDF documents. It extracts text page by page, shows a preview, organizes findings into clear sections, and creates a DOCX report.

The project has two modes:

- **Offline mode (default):** runs locally without an API key. It finds exact shared sentences, sentences that appear in only one PDF, and simple labeled details such as dates, deadlines, and amounts. The report clearly says that no AI model was used.
- **Gemini adapter:** the structured Gemini integration is included, but live requests are disabled by default. Read the eligibility note below before anyone configures it.

## Important Gemini API eligibility note

Google's current [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms) say that API users must be 18 or older and that an API client must not be directed to, or likely to be accessed by, people under 18. The terms also describe the API as for professional or business use, not consumer use.

Because this is a student project, live Gemini calls stay disabled in the starter. If the project may be used by anyone under 18, do not enable Gemini for it. If an adult-only demonstration is being considered, an eligible adult internship supervisor must review the current terms and manage that setup. A setting or age notice in this project cannot override the provider's terms. Do not create, borrow, or share an API key for this project.

The assignment allows another approved LLM provider. An adult internship supervisor can decide whether a different provider is suitable for the project and its audience. The current offline mode is available while that decision is pending.

## Features

- Upload two PDFs and see both file names.
- Reject wrong extensions, empty files, non-PDF data, password-protected PDFs, and PDFs with no readable text.
- Extract readable text separately and keep one-based page numbers.
- Preview extracted character counts and a short text sample.
- Compare exact shared sentences and sentences that do not appear verbatim in the other PDF while offline.
- Compare simple labeled fields such as programme dates, attendance, stipend, eligibility, and deadlines.
- Display separate summaries, similarities, differences, key details, conclusion, and limitations.
- Download a DOCX report with the same report sections.
- Clear the current upload and start again.
- Include a structured Gemini response model and validate source quotes against the cited page before display or export when the Gemini adapter is operated in a permitted adult-only setting.

## Project layout

    ai-document-comparison-assistant/
    ├── app.py
    ├── document_reader.py
    ├── comparison.py
    ├── offline_comparison.py
    ├── report_generator.py
    ├── requirements.txt
    ├── .env.example
    ├── .gitignore
    ├── README.md
    ├── .devcontainer/
    │   └── devcontainer.json
    ├── sample_documents/
    │   ├── document_a.pdf
    │   ├── document_b.pdf
    │   └── README.md
    └── tests/
        └── test_project.py

## Run locally

Use Python 3.10 or newer.

### Windows PowerShell

    cd ai-document-comparison-assistant
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

### macOS or Linux

    cd ai-document-comparison-assistant
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Streamlit opens the app in a browser. Offline comparison works without an API key. The Gemini path remains disabled unless an eligible adult supervisor has reviewed the provider terms and manages a permitted adult-only setup.

## Try the sample PDFs

In the app, upload:

- Document A: sample_documents/document_a.pdf
- Document B: sample_documents/document_b.pdf

These are fictional one-page internship policy examples. They include differences in dates, programme length, eligibility, stipend, attendance, work arrangement, and final project deadlines.

The default offline report labels exact wording matches and differences. It does not claim that two differently worded sentences have the same meaning.

## Run the offline tests

The tests do not make Gemini API calls.

    python -m unittest discover -s tests -v

They cover page-aware text extraction, invalid and unreadable PDFs, source-quote checks, offline comparison results, the default Gemini safety gate, and DOCX report sections.

## Put the project on GitHub

1. Create a new repository on GitHub. Keep it private while reviewing the project if you prefer.
2. Upload the contents of this project folder, including the sample PDFs and the .devcontainer folder. Do not upload a real .env file or API key.
3. Check the repository file list and confirm that .env is not included.
4. Add a short repository description, such as “Streamlit PDF comparison internship project.”
5. Share the repository with your internship mentor using the method they requested.

You can also create a local Git repository and push it using GitHub's published setup steps:

    git init
    git add .
    git commit -m "Build document comparison assistant"

Then create an empty repository on GitHub and follow its instructions for connecting the local repository and pushing the first commit. Do not paste passwords or API keys into Git commands or source files.

## Open it in GitHub Codespaces

1. Upload the project to a GitHub repository.
2. On the repository page, select **Code**, open the **Codespaces** tab, and choose **Create codespace**.
3. The included dev container installs the Python requirements and forwards port 8501.
4. Open the Codespaces terminal and run:

       python -m streamlit run app.py

5. Open the forwarded Streamlit port when GitHub shows it. GitHub documents this flow in its [Codespaces port-forwarding guide](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace).

Codespaces ports are private by default. Do not make a project public just to test it. Keep any permitted adult-managed API secret outside the repository and follow the provider's terms.

## How the application works

1. Streamlit accepts two PDF uploads and displays their file names.
2. document_reader.py validates each file and extracts text page by page with pypdf.
3. The app shows page counts, readable character counts, a short preview, and any pages with no extracted text.
4. Offline mode compares exact sentence wording and simple labeled fields. It makes no API request.
5. The optional Gemini adapter asks for structured JSON with separate summaries, similarities, differences, key details, a conclusion, and limitations.
6. Pydantic checks the response shape. The app also checks that each returned quote appears on its cited source page. Invalid quotes are not displayed or exported.
7. report_generator.py creates a DOCX report with the same sections shown in the app.

## Limits and privacy

- Scanned or image-only PDFs need OCR. OCR is not included. A PDF with no readable text is rejected; unreadable pages in an otherwise readable PDF are listed as limitations and excluded.
- Offline mode is a basic text comparison, not an AI summary. It can miss paraphrases, tables, text in columns, and context. Different wording is not automatically a meaningful change.
- Source-quote checks confirm that cited words occur on a page; they do not prove that every explanation is semantically correct.
- Each PDF is limited to 20 MB by default, and the combined text sent to Gemini is limited to 40,000 characters by default. Oversized comparisons receive a clear message rather than being silently truncated.
- This tool is informational. It does not decide whether a document is legally safe, compliant, or equivalent.
- Offline mode does not send PDF text to an AI provider. If a permitted external provider is configured by an eligible adult, extracted text leaves the local app and provider data terms apply. Do not upload private or sensitive documents.
- The app has no user accounts or access control. Do not expose it publicly with private PDFs.

## Configuration

The .env.example file documents the default file and text limits and keeps Gemini disabled. The project does not include an API key. An adult supervisor should review current provider requirements before configuring any external AI service. Never commit .env or a provider secret.
