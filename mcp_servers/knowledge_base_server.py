"""Knowledge base MCP server: search_knowledge_base over a ChromaDB
collection seeded from mcp_servers/data/faq_docs.py. Uses Chroma's bundled
default embedding function (ONNX MiniLM, no torch dependency).
"""

import sys
from pathlib import Path

import chromadb
from mcp.server.fastmcp import FastMCP

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data.faq_docs import FAQ_DOCS  # noqa: E402

mcp = FastMCP("knowledge_base")

_client = chromadb.EphemeralClient()
_collection = _client.get_or_create_collection("faq")
_collection.add(
    ids=[doc["id"] for doc in FAQ_DOCS],
    documents=[f"{doc['question']} {doc['answer']}" for doc in FAQ_DOCS],
    metadatas=[{"question": doc["question"], "answer": doc["answer"]} for doc in FAQ_DOCS],
)


@mcp.tool()
def search_knowledge_base(query: str) -> str:
    """Search the FAQ knowledge base for an answer to a caller's question.

    Args:
        query: The caller's question, in natural language.
    """
    results = _collection.query(query_texts=[query], n_results=2)
    metadatas = results.get("metadatas") or [[]]
    matches = metadatas[0]

    if not matches:
        return "No relevant FAQ entry found."

    lines = [f"Q: {m['question']}\nA: {m['answer']}" for m in matches]
    return "\n\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
