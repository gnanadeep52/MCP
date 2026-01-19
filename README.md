# MCP-Based Real-Time Web Search for AI Agents

This project implements an MCP (Model Context Protocol) server that exposes a real-time web search tool powered by the Tavily AI search engine.

The server allows any AI agent or LLM to perform live internet searches without embedding search logic, SDKs, or API keys directly into the model or agent code.

# Problem This Solves

LLMs are limited to their training data and cannot access:

- Current news

- Live prices

- Recent documentation

- Breaking events

- Real-time facts

# Traditionally, adding web search requires:

- Hard-coding APIs into agents

- Tight coupling between model and tools

- Rewriting logic when changing search providers

This project solves that by separating web search execution from AI reasoning.

# Execution Flow

- An AI agent connects to the MCP server

- The agent lists available tools

- The user asks a question requiring live information

- The LLM selects tavily_search

- The MCP server:

   1. Executes the Tavily search

   2. Formats results and summaries

- Results are returned to the agent

- The LLM produces a final, grounded response

# Key Benefits

- Model-agnostic — works with OpenAI, Anthropic, local models, etc.

- Live web access — up-to-date answers

- Clean separation of concerns

- No search SDK inside the agent

- Easy to swap search providers

- Cross-platform (Windows compatible)

# Parameters:

- query – search query string

- max_results – number of results to return

- include_answer – include Tavily’s AI summary

## MCP (Model Context Protocol)

MCP (Model Context Protocol) is an open-source standard for connecting AI applications to external systems.

![alt text](image.png)

 The MCP host accomplishes this by creating one MCP client for each MCP server. Each MCP client maintains a dedicated connection with its corresponding MCP server.

 Local MCP servers that use the STDIO transport typically serve a single MCP client, whereas remote MCP servers that use the Streamable HTTP transport will typically serve many MCP clients.

 ## The key participants in the MCP architecture are:

MCP Host: The AI application that coordinates and manages one or multiple MCP clients

MCP Client: A component that maintains a connection to an MCP server and obtains context from an MCP server for the MCP host to use

MCP Server: A program that provides context to MCP clients

Example: Visual Studio Code acts as an MCP host. When Visual Studio Code establishes a connection to an MCP server, such as the local file system server , the Visual Studio Code runtime instantiates an MCP client object that maintains the connection to the local file system server.


# Layers

Data layer: Defines the JSON-RPC based protocol for client-server communication, including lifecycle management, and core primitives, such as tools, resources, prompts and notifications.

Transport layer: Defines the communication mechanisms and channels that enable data exchange between clients and servers, including transport-specific connection establishment, message framing, and authorization.

# Core primitives that servers can expose

Tools: Executable functions that AI applications can invoke to perform actions (e.g., file operations, API calls, database queries)

Method	       Purpose	                                Returns
tools/list	  Discover available tools	           Array of tool definitions with schemas
tools/call	  Execute a specific tool	            Tool execution result

Resources: Data sources that provide contextual information to AI applications (e.g., file contents, database records, API responses)

Prompts: Reusable templates that help structure interactions with language models (e.g., system prompts, few-shot examples)

# Core primitives that Client can expose

Sampling: Allows servers to request language model completions from the client’s AI application. This is useful when servers’ authors want access to a language model, but want to stay model independent and not include a language model SDK in their MCP server. They can use the sampling/complete method to request a language model completion from the client’s AI application.

Elicitation: Allows servers to request additional information from users. This is useful when servers’ authors want to get more information from the user, or ask for confirmation of an action. They can use the elicitation/request method to request additional information from the user.

Logging: Enables servers to send log messages to clients for debugging and monitoring purposes.





# Flow Chart

```mermaid

sequenceDiagram
    autonumber

    participant User
    participant Agent as MCP Client / Agent
    participant LLM as OpenAI LLM
    participant Server as MCP Server (tavily_search)
    participant Tavily as Tavily API

    User->>Agent: Ask question
    Agent->>LLM: Send user query<br/>"what is machine learning?"

    LLM-->>Agent: Decide:<br/>Use tool OR answer directly

    alt Model answers directly
        Agent-->>User: Final answer
    else Model wants to use tool
        Agent->>Server: Call MCP tool<br/>tavily_search(args)
        Server->>Tavily: Perform web search
        Tavily-->>Server: Search results
        Server-->>Agent: Tool response

        Agent->>LLM: Send tool results<br/>"Give final answer"
        LLM-->>Agent: Final response
        Agent-->>User: Final answer
    end
```
