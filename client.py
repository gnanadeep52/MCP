import asyncio
import sys
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from contextlib import AsyncExitStack

# Load environment variables from .env file (e.g., OPENAI_API_KEY)
load_dotenv()

# Initialize OpenAI async client
openai_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# If no API key is found, stop execution immediately
if not openai_client.api_key:
    raise ValueError("OPENAI_API_KEY not found in .env file")

# Model used for chat completions
OPENAI_MODEL = "gpt-4o-mini"


class MCPClient:
    def __init__(self):
        # Placeholder for the MCP session once connected
        self.session: ClientSession | None = None

        # AsyncExitStack manages cleanup of async resources (streams, sessions, subprocesses)
        self.exit_stack = AsyncExitStack()

        # Shared OpenAI client
        self.openai = openai_client

    async def connect_to_server(self, server_script_path: str):
        """Launch MCP server using stdio and connect the client to it"""

        # Convert user-provided path to absolute path
        path = Path(server_script_path).resolve()

        print(f"Current working directory: {os.getcwd()}")
        print(f"Launching server script: {path}")

        # Ensure the server script actually exists
        if not path.exists():
            print("ERROR: Server file does NOT exist!")
            print("Files in current directory:", os.listdir(os.getcwd()))
            print("Hint: Make sure you're running from project root and path is correct")
            raise FileNotFoundError(f"Server script not found: {path}")

        # Parameters for launching the server over stdin/stdout
        server_params = StdioServerParameters(
            command="python",   # Run Python interpreter
            args=[str(path)],   # Run the script directly
        )

        print("Starting server subprocess...")
        # Launch server via stdio_client and get async read/write streams
        read_stream, write_stream = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )

        print("Creating MCP session...")
        # Create an MCP client session over the stdio streams
        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )

        print("Initializing session...")
        # Perform MCP initialization handshake
        await self.session.initialize()

        print("Fetching available tools...")
        # Request the list of tools from the MCP server
        tools_response = await self.session.list_tools()

        # Normalize the result to a list
        if isinstance(tools_response, (list, tuple)):
            tools = list(tools_response)
        elif hasattr(tools_response, "tools"):
            tools = tools_response.tools
        else:
            tools = []

        # Extract tool names for display
        tool_names = []
        for t in tools:
            if isinstance(t, dict):
                name = t.get("name")
            else:
                name = getattr(t, "name", None)

            if name:
                tool_names.append(name)

        print("\nConnected successfully!")
        print("Available tools:", tool_names or "[none found]")

        return tool_names

    async def process_query(self, query: str) -> str:
        """Send user query to OpenAI, run tools if needed, return final answer"""

        # Ensure client is connected
        if not self.session:
            return "Error: Not connected to MCP server"

        # Fetch tools again so OpenAI always sees latest tool list
        tools_response = await self.session.list_tools()

        # Normalize tool list format
        if isinstance(tools_response, (list, tuple)):
            tools = list(tools_response)
        elif hasattr(tools_response, "tools"):
            tools = tools_response.tools
        else:
            tools = []

        # Convert MCP tool info into OpenAI function calling format
        available_tools = []
        for t in tools:
            if isinstance(t, dict):
                name = t.get("name")
                desc = t.get("description", "")
                params = t.get("parameters", {"type": "object", "properties": {}})
            else:
                name = getattr(t, "name", None)
                desc = getattr(t, "description", "")
                params = getattr(t, "inputSchema", {"type": "object", "properties": {}})

            if name:
                available_tools.append({
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": desc,
                        "parameters": params
                    }
                })

        # System instructions + user query
        messages = [
            {"role": "system", "content": (
                "You are a helpful, concise assistant with access to real-time web search via 'tavily_search'.\n"
                "Use the tool ONLY when necessary for external information.\n"
                "For general questions, answer from your training.\n"
                "Be accurate and cite sources if you use tools."
            )},
            {"role": "user", "content": query}
        ]

        # First model call – to decide whether to use tools
        try:
            response = await self.openai.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                tools=available_tools or None,
                tool_choice="auto",  # let the model decide
                temperature=0.1,
                max_tokens=1000
            )
        except Exception as e:
            return f"OpenAI API error: {str(e)}"

        msg = response.choices[0].message

        # If model answered directly, return the answer
        if not msg.tool_calls:
            return msg.content or "(no response)"

        # Otherwise include tool-call decision into the messages history
        messages.append(msg.model_dump(exclude_none=True))

        # Execute each tool call requested by model
        for call in msg.tool_calls:
            name = call.function.name

            # Parse the JSON arguments
            try:
                args = json.loads(call.function.arguments)
            except:
                args = {}
                print("[Warning] Invalid tool arguments JSON")

            print(f"[Calling tool] {name} {args}")

            # Execute tool through MCP server
            try:
                result = await self.session.call_tool(name, args)
            except Exception as e:
                result = f"Tool execution failed: {str(e)}"

            # Add tool result to conversation history
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "name": name,
                "content": str(result)
            })

        # Second OpenAI call – now including tool results
        try:
            final = await self.openai.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                temperature=0.1,
                max_tokens=1000
            )
            return final.choices[0].message.content or "(final response empty)"
        except Exception as e:
            return f"Final OpenAI call failed: {str(e)}"

    async def chat_loop(self):
        """Simple command-line chat loop for user interaction"""
        print("\nChat started! Type your question or 'quit' to exit.\n")

        while True:
            # Read user input
            query = input("You: ").strip()

            # Exit keywords
            if query.lower() in ("quit", "exit", "q"):
                print("Goodbye!")
                break

            # Skip empty messages
            if not query:
                continue

            print("\nThinking...")

            # Process user query through OpenAI + MCP tools
            answer = await self.process_query(query)
            print("Agent:", answer)
            print("─" * 70)

    async def cleanup(self):
        """Close server, streams, and session cleanly"""
        await self.exit_stack.aclose()


async def main():
    # Expect a server script path as a command-line argument
    if len(sys.argv) < 2:
        print("Usage: python client.py <server_file_path>")
        print("Example: python client.py src/server.py")
        sys.exit(1)

    client = MCPClient()

    try:
        # Connect to server using the given script path
        await client.connect_to_server(sys.argv[1])

        # Start interactive chat
        await client.chat_loop()
    finally:
        # Ensure cleanup always runs
        await client.cleanup()


# Entry point – run the async main function
if __name__ == "__main__":
    asyncio.run(main())
