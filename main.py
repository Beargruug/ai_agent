import os
import argparse
from dotenv import load_dotenv
from google import genai
from google.genai import types
from prompts import system_prompt
from functions.call_function import available_functions, call_function


def main():
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    parser = argparse.ArgumentParser(description="Chatbot")
    parser.add_argument("user_prompt", type=str, help="User prompt")
    parser.add_argument("--verbose", action="store_true",
                        help="Enable verbose output")
    args = parser.parse_args()

    # Conversation history
    messages = [
        types.Content(role="user", parts=[types.Part(text=args.user_prompt)])
    ]

    # Agent loop (max 20 iterations)
    for iteration in range(20):
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=messages,
            config=types.GenerateContentConfig(
                tools=[available_functions],
                system_instruction=system_prompt,
                temperature=0,
            ),
        )

        if response.usage_metadata is None:
            raise Exception("usage_metadata is empty")

        if args.verbose:
            metadata = response.usage_metadata
            print(f"[Iteration {iteration + 1}]")
            print(f"  Prompt tokens: {metadata.prompt_token_count}")
            print(f"  Response tokens: {metadata.candidates_token_count}")

        # Step 1: Add model's response (candidates) to conversation history
        if response.candidates:
            for candidate in response.candidates:
                if candidate.content is not None:
                    messages.append(candidate.content)

        # Step 2: Check if model wants to call functions
        fun_calls = response.function_calls

        if not fun_calls:
            # No function calls = final answer
            print("Final response:")
            print(response.text)
            return  # Exit successfully

        # Step 3: Execute all requested function calls
        function_response_parts = []

        for function_call in fun_calls:
            tool_content = call_function(function_call, verbose=args.verbose)

            # Validate the tool response
            if not tool_content.parts:
                raise Exception("Function call result has no parts")

            function_response = tool_content.parts[0].function_response
            if function_response is None:
                raise Exception("Function response is None")

            if function_response.response is None:
                raise Exception("Function response.response is None")

            # Collect the function response part
            function_response_parts.append(tool_content.parts[0])

            if args.verbose:
                print(f"  -> {function_response.response}")

        # Step 4: Add function results back to conversation as "user" message
        messages.append(types.Content(
            role="user", parts=function_response_parts))

    # If we reach here, we hit max iterations without a final response
    print("Error: Agent reached maximum iterations (20) without producing a final response.")
    raise SystemExit(1)


if __name__ == "__main__":
    main()
