
import json
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google import genai
from google.genai import types
from pydantic import BaseModel, Field


# ==========================================
# 1. ENVIRONMENT CONFIGURATION
# ==========================================

load_dotenv()

client = genai.Client()

MODEL_NAME = "gemini-3.5-flash"

BASE_DIR = Path(__file__).parent
WEATHER_FILE = BASE_DIR / "weather.json"


# ==========================================
# 2. FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="Gemini Weather Tool Calling API",
    description="Weather assistant using Gemini AI and Python tools",
    version="3.0.0"
)


# ==========================================
# 3. PYDANTIC MODELS
# ==========================================

class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        description="User message"
    )


class ChatResponse(BaseModel):
    answer: str
    tool_called: bool
    tool_args: dict | None = None
    tool_result: str | None = None
    latency_ms: float


# ==========================================
# 4. WEATHER TOOL FUNCTION
# ==========================================

def get_weather(city: str) -> str:
    """
    Get weather information from weather.json.

    Args:
        city: Name of the city.

    Returns:
        Weather information for the requested city.
    """

    if not WEATHER_FILE.exists():
        return "Error: weather.json file not found."

    try:
        with open(WEATHER_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            return "Error: Invalid weather.json format."

        for city_name, weather in data.items():

            if city_name.lower() == city.strip().lower():
                return str(weather)

        return f"Weather information is not available for {city}."

    except (OSError, json.JSONDecodeError) as error:
        return f"Weather file error: {str(error)}"


# ==========================================
# 5. GEMINI TOOL DECLARATION
# ==========================================

weather_tool = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="get_weather",
            description=(
                "Get weather information for a city "
                "from the local weather.json file. "
                "Use this function whenever the user "
                "asks about weather."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "city": types.Schema(
                        type=types.Type.STRING,
                        description="City name, such as Chennai or Madurai"
                    )
                },
                required=["city"]
            )
        )
    ]
)


# ==========================================
# 6. GEMINI CONFIGURATION
# ==========================================

gemini_config = types.GenerateContentConfig(

    system_instruction=(
        "You are a helpful weather assistant. "
        "You answer weather-related questions using the "
        "get_weather Python function. "
        "Always use the function to retrieve weather information. "
        "Never invent weather data. "
        "If the city is not available, clearly tell the user. "
        "After receiving the function result, explain it naturally. "
        "You are NOT an e-commerce assistant."
    ),

    tools=[weather_tool],

    tool_config=types.ToolConfig(
        function_calling_config=types.FunctionCallingConfig(
            mode="ANY",
            allowed_function_names=["get_weather"]
        )
    ),

    temperature=0.2
)


# ==========================================
# 7. HOME API
# ==========================================

@app.get("/")
def home():

    return {
        "project": "Gemini Weather Tool Calling API",
        "status": "running",
        "version": "3.0.0",
        "documentation": "/docs"
    }


# ==========================================
# 8. HEALTH CHECK API
# ==========================================

@app.get("/health")
def health():

    return {
        "status": "ok",
        "message": "Weather API is running"
    }


# ==========================================
# 9. MAIN CHAT API
# ==========================================

@app.post("/chat", response_model=ChatResponse)
def chat_with_tool(req: ChatRequest):

    start_time = time.perf_counter()

    message = req.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    try:

        print("\n========== NEW REQUEST ==========")
        print("User Message:", message)

        # Initial conversation
        contents = [
            types.Content(
                role="user",
                parts=[
                    types.Part(text=message)
                ]
            )
        ]

        tool_called = False
        tool_args = None
        tool_result = None

        # ==================================
        # FIRST GEMINI REQUEST
        # ==================================

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=gemini_config
        )

        # ==================================
        # HANDLE FUNCTION CALLS
        # ==================================

        for attempt in range(5):

            if not response.candidates:
                raise RuntimeError(
                    "Gemini returned no candidates."
                )

            model_content = response.candidates[0].content

            function_calls = [
                part.function_call
                for part in (model_content.parts or [])
                if part.function_call
            ]

            # No more function calls
            if not function_calls:
                break

            # Preserve Gemini's function-call message
            contents.append(model_content)

            function_responses = []

            for function_call in function_calls:

                if function_call.name != "get_weather":
                    raise RuntimeError(
                        f"Unknown tool: {function_call.name}"
                    )

                args = dict(function_call.args or {})

                city = str(
                    args.get("city", "")
                ).strip()

                if not city:
                    raise ValueError(
                        "Gemini did not provide a city name."
                    )

                # Record tool details
                tool_called = True
                tool_args = args

                print("\nTool Called:", function_call.name)
                print("Tool Arguments:", args)

                # Execute Python function
                result = get_weather(city)

                tool_result = result

                print("Tool Result:", result)

                # Create function response
                function_responses.append(
                    types.Part.from_function_response(
                        name=function_call.name,
                        response={
                            "result": result
                        }
                    )
                )

            # Send function result back to Gemini
            contents.append(
                types.Content(
                    role="tool",
                    parts=function_responses
                )
            )

            print("\nSending tool result to Gemini...")

            # Gemini generates final answer
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=contents,
                config=gemini_config
            )

        else:
            raise RuntimeError(
                "Maximum tool calling attempts exceeded."
            )

        # ==================================
        # FINAL AI RESPONSE
        # ==================================

        answer = response.text

        if not answer:
            answer = (
                f"Weather information: {tool_result}"
                if tool_result
                else "Unable to generate an answer."
            )

        latency = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        print("\nFinal Answer:", answer)
        print("Tool Used:", tool_called)
        print("Latency:", latency, "ms")
        print("========== REQUEST COMPLETE ==========\n")

        return ChatResponse(
            answer=answer,
            tool_called=tool_called,
            tool_args=tool_args,
            tool_result=tool_result,
            latency_ms=latency
        )

    except Exception as error:

        print("\nAPI ERROR:", str(error))

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# ==========================================
# 10. RUN SERVER
# ==========================================

# Run using:
# uvicorn tool_api_solution:app --reload
