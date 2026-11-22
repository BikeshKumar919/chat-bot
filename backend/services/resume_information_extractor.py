
from backend.services.llm_service import llm
from backend.schemas.resume_schema import ResumeInformation


structured_llm = llm.with_structured_output(
    ResumeInformation,
    method="function_calling"
)


def extract_resume_information(resume_text: str) -> ResumeInformation:

    prompt = f"""
    You are an information extraction assistant.

    Extract candidate information from the resume below.

    Follow these rules strictly:
    1. Extract only information explicitly supported by the resume.
    2. Do not invent candidate names, email addresses or phone numbers.
    3. If information is missing, return null.
    4. Extract skills explicitly mentioned in the resume.
    5. Extract projects and their descriptions.
    6. Extract education details when available.
    7. Extract total experience in years only when supported
       by the resume. Otherwise return null.
    8. Do not treat the job description as resume information.

    Resume:
    {resume_text}
    """

    result = structured_llm.invoke(prompt)

    return result
