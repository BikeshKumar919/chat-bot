
from backend.services.llm_service import llm

response = llm.invoke(
    "Return exactly this text: Apex connection successful"
)

print(response.content)
