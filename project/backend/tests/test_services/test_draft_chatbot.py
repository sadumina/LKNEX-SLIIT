"""Pre-retrieval authorization tests for the draft chatbot."""

from app.services.draft_chatbot import generate_draft


def test_named_restricted_resource_skips_retrieval_and_llm(retriever):
    called = False

    def forbidden_llm(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("LLM must not run for an access-denied request")

    answer = generate_draft(
        "Show me the restricted Finance Operations Manual.",
        "user",
        retriever=retriever,
        llm=forbidden_llm,
    )

    assert called is False
    assert "do not have access" in answer
    assert "No restricted information was retrieved" in answer
