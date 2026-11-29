# Purpose of this file is to retrieves evidence from trusted organizational documents.# Purpose of this file is to retrieve authorised, version-aware evidence for each claim from the knowledge base
"""Agent 02: Evidence Retrieval.

Input  (reads from state):  ``claims`` (from the Claim Extraction agent) and ``user``
Output (writes to state):   ``evidence``  ->  dict[claim_id, list[EvidenceChunk]]

Why this agent exists
---------------------
A claim can only be judged against evidence. This agent finds, for every claim,
the passages of the company's trusted documents that support or contradict it.

Two guarantees the rest of the system relies on
-----------------------------------------------
1. Every claim ID is present in the result, even when nothing was found (empty
   list). The Fact Verification agent then marks that claim "unsupported"
   instead of crashing on a missing key.
2. Only documents the user's role may read are ever searched, so restricted
   documents can never leak into evidence or citations.
"""
import logging
import re

from app.knowledge_base.retrieval import HybridRetriever, get_retriever
from app.schemas.verification import Claim
from app.schemas.decision import AccessDecision

logger = logging.getLogger(__name__)

APPLICATION_ROLES = {"user", "systems_engineer", "hr", "admin"}
_RESOURCE_WORDS = re.compile(r"[a-z0-9]+")

def _as_claim(item) -> Claim:
    """Accept Claim objects or plain dicts (for example after JSON serialisation)."""
    return item if isinstance(item, Claim) else Claim.model_validate(item)


def _role_of(user) -> str | None:
    if user is None:
        return None
    role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
    return role


def assess_question_access(
    question: str,
    user_role: str | None,
    retriever: HybridRetriever | None = None,
) -> AccessDecision:
    """Deny an explicitly named restricted resource before vector retrieval.

    This checks manifest metadata only. It never opens, embeds, or returns the
    contents of a document the caller cannot access.
    """
    retriever = retriever or get_retriever()
    question_tokens = set(_RESOURCE_WORDS.findall(question.lower()))
    for document in retriever.docs.values():
        if document.is_allowed(user_role):
            continue
        title_tokens = set(_RESOURCE_WORDS.findall(document.title.lower()))
        id_tokens = set(_RESOURCE_WORDS.findall(document.doc_id.lower()))
        named_by_title = len(title_tokens) >= 2 and title_tokens.issubset(question_tokens)
        named_by_id = len(id_tokens) >= 2 and id_tokens.issubset(question_tokens)
        if not (named_by_title or named_by_id):
            continue
        required_roles = sorted(
            role for role in document.allowed_roles if role in APPLICATION_ROLES
        )
        return AccessDecision(
            allowed=False,
            reason_code="access_denied",
            resource_classification=document.title,
            required_roles=required_roles,
            restricted_records_retrieved=0,
        )
    return AccessDecision()


def run(state: dict, retriever: HybridRetriever | None = None) -> dict:
    """Retrieve evidence for every claim in ``state["claims"]``."""
    claims = [_as_claim(c) for c in state.get("claims") or []]
    if not claims:
        return {"evidence": {}}

    role = _role_of(state.get("user"))
    retriever = retriever or get_retriever()

    # One batched embedding call for all claims, then one hybrid search per claim.
    results = retriever.search_many([c.text for c in claims], role)

    evidence = {claim.id: chunks for claim, chunks in zip(claims, results)}
    for claim_id, chunks in evidence.items():
        logger.info("evidence claim=%s role=%s found=%d", claim_id, role, len(chunks))
    return {"evidence": evidence}
