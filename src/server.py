
import os
from typing import Any, Dict, List

from mcp.server.fastmcp import FastMCP
from tavily import TavilyClient
from dotenv import load_dotenv


# Load environment variables (TAVILY_API_KEY must be in .env)
load_dotenv()

# Initialize MCP server
mcp = FastMCP("Tavily Search Server")

# Tavily client
tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

if not os.getenv("TAVILY_API_KEY"):
    print("WARNING: TAVILY_API_KEY not found in .env file!")
    print("The tool will return an error until you add a valid key.")

@mcp.tool()
def tavily_search(
    query: str,
    max_results: int = 8,
    include_answer: bool = True
) -> List[Dict[str, Any]]:
    """
    Perform an intelligent web search using Tavily AI search engine.
    
    Returns relevant results including titles, URLs, content snippets,
    and (if enabled) a direct AI-generated answer.
    
    Best for: current events, facts, prices, news, research, documentation, etc.
    """
    if not os.getenv("TAVILY_API_KEY"):
        return [{"error": "Tavily API key missing. Please set TAVILY_API_KEY in .env"}]

    try:
        print(f"[Tavily] Searching for: {query}")
        
        response = tavily.search(
            query=query,
            max_results=max_results,
            search_depth="advanced",        # better quality
            include_answer=include_answer,
            include_raw_content=False,      # keeps response smaller
        )

        formatted = []

        # Add direct AI-generated answer if available
        if include_answer and response.get("answer"):
            formatted.append({
                "type": "direct_answer",
                "content": response["answer"]
            })

        # Add individual search results
        for result in response.get("results", []):
            formatted.append({
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "content": result.get("content", "")[:900],  # limit length
                "score": result.get("score", 0.0)
            })

        print(f"[Tavily] Found {len(formatted)} result(s)")
        return formatted or [{"message": "No relevant results found"}]

    except Exception as e:
        print(f"[Tavily] Error: {str(e)}")
        return [{"error": f"Tavily search failed: {str(e)}"}]


if __name__ == "__main__":
    # print("=== MCP Server Starting (Tavily Search only) ===")
    # print("Transport: stdio")
    # print("Tavily key present:", "Yes" if os.getenv("TAVILY_API_KEY") else "NO")
    # print("Ready - waiting for client connection...\n")

    mcp.run(transport="stdio")








