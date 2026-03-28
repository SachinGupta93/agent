import os
from typing import List
from enum import Enum
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import time

load_dotenv()

# Google & Gmail Imports
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# AI Imports (Using Gemini)
from langchain_google_genai import ChatGoogleGenerativeAI

# --- STEP 1: DEFINE THE STRUCTURE (BRAIN) ---
class Category(str, Enum):
    URGENT = "Urgent"
    NEWSLETTER = "Newsletter"
    PROMOTIONAL = "Promotional"
    PERSONAL = "Personal"
    SPAM = "Spam"
class EmailAnalysis(BaseModel):
    summary: str 
    category: Category
    priority_score: int
    # NEW: Forces the AI to justify its score
    reasoning: str = Field(description="Internal logic for the category and priority choice.")
    # NEW: Specific entities for a student developer
    key_entities: List[str] = Field(description="Names of companies, people, or technologies mentioned.")

# --- STEP 2: THE GMAIL BODY (ARMS) ---
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def get_gmail_service():
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return build('gmail', 'v1', credentials=creds)

def fetch_emails(service, count=3):
    results = service.users().messages().list(userId='me', q="is:unread", maxResults=count).execute()
    messages = results.get('messages', [])
    emails = []
    for msg in messages:
        m = service.users().messages().get(userId='me', id=msg['id']).execute()
        emails.append(m['snippet'])
    return emails

# --- STEP 3: THE MAIN LOOP (INTEGRATION) ---
def main():
    # Initialize Gemini (Ensure GOOGLE_API_KEY is in your environment variables)
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash")
    structured_llm = llm.with_structured_output(EmailAnalysis)

    print("--- 📬 Connecting to Gmail... ---")
    service = get_gmail_service()
    raw_emails = fetch_emails(service)

    print(f"--- 🧠 Analyzing {len(raw_emails)} emails... ---\n")
    
    for i, content in enumerate(raw_emails):
        # The AI "thinks" here
        analysis = structured_llm.invoke(f"Analyze this email snippet: {content}")
        
        print(f"📧 EMAIL #{i+1}")
        print(f"Summary: {analysis.summary}")
        print(f"Category: {analysis.category.value} | Priority: {analysis.priority_score}/10")
        print(f"Reasoning: {analysis.reasoning}")
        print(f"Key Entities: {', '.join(analysis.key_entities)}")
        print("-" * 30)

if __name__ == "__main__":
    while True:
        try:
            main()
            print("Done. Sleeping for 10 minutes...")
            time.sleep(600) # 600 seconds = 10 minutes
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(60) # Wait a bit before retrying if there's an error