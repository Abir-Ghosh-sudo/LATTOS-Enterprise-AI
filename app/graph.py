
from typing import TypedDict, Any

from langgraph.graph import StateGraph, START, END

from app.observability import trace
from app.cloud import embed, answer as generate_answer
from app.vector import search
from app.config import settings
from app.guardrails import check_input, check_output



# Graph State

class State(TypedDict, total=False):
    question: str
    principal: Any
    passages: list[dict[str, Any]]
    answer: str
    sources: list[dict[str, Any]]
    status: str
    history: list[dict[str, Any]]



# Input Guardrail


@trace("guard")
def guard(s: State) -> dict:
    question = check_input(s["question"])

    return {
        "question": question
    }



# Document Retrieval


@trace("retrieve")
def retrieve(s: State) -> dict:
    principal = s["principal"]

    history = s.get("history", [])

    prior_questions = [
        message["content"]
        for message in history
        if message.get("role") == "user"
        and message.get("content")
    ]

    if prior_questions:
        query = (
            prior_questions[-1]
            + "\nFollow-up: "
            + s["question"]
        )
    else:
        query = s["question"]

    query_vector = embed(query)

    hits = search(
        principal.tenant,
        query_vector,
        principal.groups,
        principal.subject,
    )

    min_relevance = settings().min_relevance

    hits = [
        hit
        for hit in hits
        if hit["score"] is not None
        and hit["score"] >= min_relevance
    ]

    sources = [
        {
            "index": i + 1,
            "document_id": hit["metadata"].get("document_id", ""),
            "title": hit["metadata"].get("title", ""),
            "page": hit["metadata"].get("page", 1),
            "excerpt": hit["metadata"].get("text", "")[:320],
        }
        for i, hit in enumerate(hits)
    ]

    return {
        "passages": hits,
        "sources": sources,
    }



# Conditional Routing


def route(s: State) -> str:
    if s.get("passages"):
        return "generate"

    return "no_evidence"



# No Evidence Response


@trace("no_evidence")
def no_evidence(s: State) -> dict:
    return {
        "answer": (
            "I could not find supporting evidence in "
            "documents you are authorized to access."
        ),
        "status": "no_evidence",
    }


# AI Answer Generation

@trace("generate")
def generate(s: State) -> dict:
    evidence = "\n\n".join(
        (
            f'[{i + 1}] '
            f'{hit["metadata"].get("title", "Document")}, '
            f'page {hit["metadata"].get("page", 1)}: '
            f'{hit["metadata"].get("text", "")}'
        )
        for i, hit in enumerate(s["passages"])
    )

    response = generate_answer(
        s["question"],
        evidence,
        s.get("history", []),
    )

    return {
        "answer": response,
        "status": "answered",
    }


# Output Guardrail

@trace("validate")
def validate(s: State) -> dict:
    validated_answer = check_output(s["answer"])

    return {
        "answer": validated_answer,
    }


# Build LangGraph Workflow


def make_graph():
    graph_builder = StateGraph(State)

    graph_builder.add_node("guard", guard)
    graph_builder.add_node("retrieve", retrieve)
    graph_builder.add_node("no_evidence", no_evidence)
    graph_builder.add_node("generate", generate)
    graph_builder.add_node("validate", validate)

    graph_builder.add_edge(START, "guard")
    graph_builder.add_edge("guard", "retrieve")

    graph_builder.add_conditional_edges(
        "retrieve",
        route,
        {
            "generate": "generate",
            "no_evidence": "no_evidence",
        },
    )

    graph_builder.add_edge("generate", "validate")
    graph_builder.add_edge("validate", END)
    graph_builder.add_edge("no_evidence", END)

    return graph_builder.compile()


# Initialize Graph

graph = make_graph()



# Public Chat Interface


@trace("chat")
def chat(p, question: str, history=None) -> dict:

    result = graph.invoke(
        {
            "principal": p,
            "question": question,
            "history": history or [],
        }
    )

    return {
        "answer": result["answer"],
        "sources": result.get("sources", []),
        "status": result.get("status", "answered"),
    }
