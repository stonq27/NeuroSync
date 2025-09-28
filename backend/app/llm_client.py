import google.generativeai as genai
import json
import os
import re
import base64 # Import base64 for robust image handling

# Configure API key
# NOTE: Replace the placeholder below with the secure environment variable loading from .env
# The key should be loaded from os.getenv("GOOGLE_API_KEY") 
genai.configure(api_key="AIzaSyA5Q_gIvKuWeGsMhc6BzFEpQbRpMiQUrv0")

# Use a valid model
MODEL_NAME = "gemini-2.5-flash" 
model = genai.GenerativeModel(MODEL_NAME)


def describe_image(image_bytes: bytes, mime_type: str, user_id: str, title: str) -> str:
    """
    Sends image data to Gemini for description and contextualization.
    The response text is what will be embedded for memory.
    
    FIX: The system instruction is now prepended to the prompt text because 
    the 'system_instruction' and 'config' keyword arguments are failing in this SDK version.
    """
    try:
        # 1. Define the system instruction and prompt for memory extraction
        system_instruction = (
            "You are the NeuroSync AI's vision processor. "
            "Your task is to analyze the provided image and generate a detailed, concise text description "
            "that captures all relevant information for future retrieval. "
            "Focus on objects, actions, text, and the context of the image. "
            "The output should be a single, detailed paragraph."
        )

        user_prompt_text = (
            f"Image analysis for user '{user_id}' (File: '{title}').\n\n"
            "Describe the image thoroughly to create a searchable memory record. "
            "What is happening? What are the key elements? What context does this image represent? "
            "Begin your description with a high-level summary."
        )
        
        # Merge system instruction with the user prompt text
        full_prompt = f"{system_instruction}\n\n--- USER PROMPT ---\n\n{user_prompt_text}"
        
        # 2. Manually Base64 encode the image bytes and construct the content part as a dictionary.
        image_data_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        image_part = {
            "inline_data": {
                "data": image_data_base64,
                "mime_type": mime_type
            }
        }
        
        # 3. FIX: Generate content without the problematic 'config' argument.
        resp = model.generate_content(
            [full_prompt, image_part]
        )
        
        text = resp.text
        if not text:
             return f"⚠️ Image processing generated no text response."

        return text
    
    except Exception as e:
        # Print the exception for debugging purposes before returning the error message
        print(f"LLM Image Description Error: {e}") 
        return f"⚠️ LLM Image Description Error: {e}"


def ask_llm(prompt: str):
    """
    Sends a prompt to the Gemini LLM and attempts to parse a JSON response.
    """
    try:
        resp = model.generate_content(prompt)

        text = None
        if hasattr(resp, "candidates") and resp.candidates:
            cand = resp.candidates[0]
            if hasattr(cand, "content") and cand.content.parts:
                text = "".join(
                    p.text for p in cand.content.parts if hasattr(p, "text")
                )

        if not text:
            return "⚠️ No response generated.", None

        # Try to parse JSON if LLM returned structured output
        parsed = None
        try:
            # 1. Try to load the entire text as JSON
            parsed = json.loads(text)
        except Exception:
            # 2. If that fails, try to find a JSON object within the text (e.g., if LLM includes markdown ```json...```)
            match = re.search(r"\{.*\}", text, re.S)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                except Exception:
                    pass

        return text, parsed

    except Exception as e:
        # This will catch LLM API errors, connection issues, etc.
        return f"⚠️ LLM error: {e}", None
