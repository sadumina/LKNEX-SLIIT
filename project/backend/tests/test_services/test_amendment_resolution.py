import sqlite3

import pytest

from app.database import documents as repository
from app.document_extraction.models import ApprovedBlock, ApprovedContent, SourceLocation
from app.knowledge_base.extraction_adapter import approved_content_to_sections
from app.schemas.auth import RegisteredUser
from app.services.amendment_resolution import (
    AmendmentResolutionService,
    CurrentEffectiveDocument,
    DenyAmendmentAccess,
    GovernedVersionMetadata,
)

DOCUMENT_ID = "DOC-AMENDMENT"
ORIGINAL_VERSION_ID = "VER-ORIGINAL"
AMENDMENT_VERSION_ID = "VER-AMENDMENT"
ORIGINAL_SHA256 = "1" * 64
AMENDMENT_SHA256 = "2" * 64
HR_ACCOUNT = RegisteredUser(id=7, email="reviewer@hr.com", role="hr")


class AllowAmendmentAccess:
    def is_authorized(
        self,
        connection,
        account,
        document_id,
        parent_version_id,
        amendment_version_id,
    ):
        return True


class FixedCurrentDocument:
    def __init__(self, state: CurrentEffectiveDocument):
        self.state = state

    def get_current_effective_document(self, connection, document_id, version_id):
        if (document_id, version_id) != (self.state.document_id, self.state.version_id):
            return None
        return self.state


class FixedApprovedContent:
    def __init__(self, content_by_version: dict[str, ApprovedContent]):
        self.content_by_version = content_by_version

    def get_approved_content(self, connection, version_id):
        return self.content_by_version.get(version_id)


@pytest.fixture
def connection():
    database = sqlite3.connect(":memory:")
    database.row_factory = sqlite3.Row
    repository.init_document_schema(database)
    _create_version(
        database,
        version_id=ORIGINAL_VERSION_ID,
        parent_version_id=None,
        upload_kind="original",
        source_sha256=ORIGINAL_SHA256,
    )
    with database:
        database.execute(
            "UPDATE governed_document_versions SET status = 'effective' WHERE version_id = ?",
            (ORIGINAL_VERSION_ID,),
        )
        database.execute(
            "UPDATE governed_documents SET status = 'active', current_version_id = ? WHERE document_id = ?",
            (ORIGINAL_VERSION_ID, DOCUMENT_ID),
        )
    _create_version(
        database,
        version_id=AMENDMENT_VERSION_ID,
        parent_version_id=ORIGINAL_VERSION_ID,
        upload_kind="amendment",
        source_sha256=AMENDMENT_SHA256,
    )
    repository.claim_review(database, AMENDMENT_VERSION_ID, HR_ACCOUNT.email)
    yield database
    database.close()


def _create_version(
    connection,
    *,
    version_id,
    parent_version_id,
    upload_kind,
    source_sha256,
):
    repository.create_document_version(
        connection,
        document_id=DOCUMENT_ID,
        version_id=version_id,
        title="Leave Policy",
        category="Policy",
        owner_id=1,
        owner_email="owner@hr.com",
        access_level="All employees",
        upload_kind=upload_kind,
        parent_version_id=parent_version_id,
        filename=f"{version_id}.txt",
        storage_path=f"governed_documents/{DOCUMENT_ID}/{version_id}.txt",
        content_type="text/plain",
        sha256=source_sha256,
        effective_date="2027-01-01",
        extracted_text="",
        extraction_quality=100,
        processing_status="ready_for_review",
    )


def _approved_content(version_id, source_sha256, sections):
    blocks = [
        ApprovedBlock(
            block_id=f"{version_id}-block-{index}",
            document_id=DOCUMENT_ID,
            version_id=version_id,
            location=SourceLocation(index=index, page=index),
            section=section_id,
            content_type="text/plain",
            method="native",
            text=f"{section_id}. Section {section_id}\n{text}",
            reviewer_id=HR_ACCOUNT.id,
            reviewed_at="2026-12-01T00:00:00Z",
        )
        for index, (section_id, text) in enumerate(sections, start=1)
    ]
    return ApprovedContent(
        document_id=DOCUMENT_ID,
        version_id=version_id,
        source_sha256=source_sha256,
        coverage_warnings=[],
        blocks=blocks,
    )


def _service(
    original_content: ApprovedContent,
    amendment_content: ApprovedContent,
    *,
    activation: bool = True,
    include_activation_policy: bool = True,
) -> AmendmentResolutionService:
    class ActivationPolicy:
        def may_prepare_activation(
            self,
            connection,
            account,
            document_id,
            parent_version_id,
            amendment_version_id,
            approved_sections,
            deleted_sections,
        ):
            return activation

    state = CurrentEffectiveDocument(
        document_id=DOCUMENT_ID,
        version_id=ORIGINAL_VERSION_ID,
        sections=approved_content_to_sections(original_content),
    )
    return AmendmentResolutionService(
        access_policy=AllowAmendmentAccess(),
        current_document_provider=FixedCurrentDocument(state),
        approved_content_provider=FixedApprovedContent(
            {
                ORIGINAL_VERSION_ID: original_content,
                AMENDMENT_VERSION_ID: amendment_content,
            }
        ),
        activation_policy=(
            ActivationPolicy() if include_activation_policy else None
        ),
    )


def _metadata(connection, version_id):
    row = repository.get_version(connection, version_id)
    return GovernedVersionMetadata.model_validate(row)


def _review(
    service: AmendmentResolutionService,
    connection: sqlite3.Connection,
    amendment_content: ApprovedContent,
    *,
    deleted_sections=(),
):
    return service.build_review(
        connection,
        HR_ACCOUNT,
        original_metadata=_metadata(connection, ORIGINAL_VERSION_ID),
        amendment_metadata=_metadata(connection, AMENDMENT_VERSION_ID),
        expected_parent_version_id=ORIGINAL_VERSION_ID,
        amendment_content=amendment_content,
        deleted_sections=deleted_sections,
    )


def _resolve(
    service: AmendmentResolutionService,
    connection: sqlite3.Connection,
    amendment_content: ApprovedContent,
    *,
    deleted_sections=(),
):
    return service.resolve_approved(
        connection,
        HR_ACCOUNT,
        original_metadata=_metadata(connection, ORIGINAL_VERSION_ID),
        amendment_metadata=_metadata(connection, AMENDMENT_VERSION_ID),
        expected_parent_version_id=ORIGINAL_VERSION_ID,
        amendment_content=amendment_content,
        deleted_sections=deleted_sections,
    )


def _save_review_and_decisions(connection, review, decisions):
    repository.replace_changes(
        connection,
        AMENDMENT_VERSION_ID,
        review.to_governance_changes(),
    )
    for row in repository.list_version_changes(connection, AMENDMENT_VERSION_ID):
        decision = decisions.get(row["section_key"])
        if decision:
            repository.decide_change(
                connection,
                row["change_id"],
                HR_ACCOUNT.email,
                decision,
                "Reviewed against approved extraction.",
            )


def test_builds_review_and_resolves_only_accepted_sections(connection):
    original = _approved_content(
        ORIGINAL_VERSION_ID,
        ORIGINAL_SHA256,
        [("1", "Twenty days"), ("2", "Manager approval required")],
    )
    amendment = _approved_content(
        AMENDMENT_VERSION_ID,
        AMENDMENT_SHA256,
        [("1", "Fourteen days"), ("3", "Carryover is prohibited")],
    )
    service = _service(original, amendment)

    review = _review(service, connection, amendment)
    changes = {change.section_id: change for change in review.changes}
    assert changes["1"].change_type == "modified"
    assert changes["2"].change_type == "unchanged"
    assert changes["3"].change_type == "added"
    assert changes["1"].original_source_references[0].source_version_id == ORIGINAL_VERSION_ID
    assert changes["1"].proposed_source_references[0].source_version_id == AMENDMENT_VERSION_ID

    _save_review_and_decisions(
        connection,
        review,
        {"1": "accepted", "3": "rejected"},
    )
    resolved = _resolve(service, connection, amendment)
    sections = {section.section_id: section for section in resolved.effective_sections}

    assert "Fourteen days" in sections["1"].text
    assert sections["1"].source_references[0].source_version_id == AMENDMENT_VERSION_ID
    assert "Manager approval required" in sections["2"].text
    assert sections["2"].source_references[0].source_version_id == ORIGINAL_VERSION_ID
    assert "3" not in sections
    assert resolved.approved_sections == ["1"]
    assert resolved.rejected_sections == ["3"]
    assert repository.current_version_id(connection, DOCUMENT_ID) == ORIGINAL_VERSION_ID
    assert repository.get_version(connection, AMENDMENT_VERSION_ID)["status"] == "proposed"


def test_explicit_approved_deletion_is_resolved(connection):
    original = _approved_content(
        ORIGINAL_VERSION_ID,
        ORIGINAL_SHA256,
        [("1", "Keep this section"), ("2", "Remove this section")],
    )
    amendment = _approved_content(
        AMENDMENT_VERSION_ID,
        AMENDMENT_SHA256,
        [("1", "Keep this section")],
    )
    service = _service(original, amendment)
    review = _review(service, connection, amendment, deleted_sections={"2"})
    assert {change.section_id: change.change_type for change in review.changes} == {
        "1": "unchanged",
        "2": "deleted",
    }

    _save_review_and_decisions(connection, review, {"2": "accepted"})
    resolved = _resolve(service, connection, amendment, deleted_sections={"2"})
    assert [section.section_id for section in resolved.effective_sections] == ["1"]


def test_incomplete_or_mismatched_approved_content_is_rejected(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    incomplete = amendment.model_copy(update={"coverage_warnings": ["missing_source_unit"]})
    service = _service(original, incomplete)

    with pytest.raises(ValueError, match="coverage warnings"):
        _review(service, connection, incomplete)

    wrong_fingerprint = amendment.model_copy(update={"source_sha256": "f" * 64})
    service = _service(original, wrong_fingerprint)
    with pytest.raises(ValueError, match="identity or fingerprint"):
        _review(service, connection, wrong_fingerprint)

    wrong_identity = amendment.model_copy(update={"document_id": "DOC-OTHER"})
    service = _service(original, wrong_identity)
    with pytest.raises(ValueError, match="identity or fingerprint"):
        _review(service, connection, wrong_identity)

    no_finalized_content = AmendmentResolutionService(
        access_policy=AllowAmendmentAccess(),
        current_document_provider=FixedCurrentDocument(
            CurrentEffectiveDocument(
                document_id=DOCUMENT_ID,
                version_id=ORIGINAL_VERSION_ID,
                sections=approved_content_to_sections(original),
            )
        ),
        approved_content_provider=FixedApprovedContent({}),
    )
    with pytest.raises(ValueError, match="not finalized and approved"):
        _review(no_finalized_content, connection, amendment)


def test_stale_parent_and_changed_version_metadata_are_rejected(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    original_metadata = _metadata(connection, ORIGINAL_VERSION_ID)
    amendment_metadata = _metadata(connection, AMENDMENT_VERSION_ID)

    with connection:
        connection.execute(
            "UPDATE governed_documents SET current_version_id = ? WHERE document_id = ?",
            ("VER-STALE", DOCUMENT_ID),
        )
    with pytest.raises(ValueError, match="stale"):
        service.build_review(
            connection,
            HR_ACCOUNT,
            original_metadata=original_metadata,
            amendment_metadata=amendment_metadata,
            expected_parent_version_id=ORIGINAL_VERSION_ID,
            amendment_content=amendment,
        )


def test_amendment_parent_must_match_expected_current_version(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    with connection:
        connection.execute(
            "UPDATE governed_document_versions SET parent_version_id = ? WHERE version_id = ?",
            ("VER-OTHER", AMENDMENT_VERSION_ID),
        )

    with pytest.raises(ValueError, match="expected parent"):
        service.build_review(
            connection,
            HR_ACCOUNT,
            original_metadata=_metadata(connection, ORIGINAL_VERSION_ID),
            amendment_metadata=_metadata(connection, AMENDMENT_VERSION_ID),
            expected_parent_version_id=ORIGINAL_VERSION_ID,
            amendment_content=amendment,
        )


def test_missing_decision_and_default_deny_guards_fail_closed(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    review = _review(service, connection, amendment)
    repository.replace_changes(
        connection,
        AMENDMENT_VERSION_ID,
        review.to_governance_changes(),
    )

    with pytest.raises(ValueError, match="explicitly reviewed"):
        _resolve(service, connection, amendment)

    row = repository.list_version_changes(connection, AMENDMENT_VERSION_ID)[0]
    repository.decide_change(
        connection,
        row["change_id"],
        HR_ACCOUNT.email,
        "accepted",
        "Reviewed.",
    )
    no_activation = _service(
        original,
        amendment,
        include_activation_policy=False,
    )
    with pytest.raises(PermissionError, match="activation_not_authorized"):
        _resolve(no_activation, connection, amendment)

    denied = AmendmentResolutionService(
        access_policy=DenyAmendmentAccess(),
        current_document_provider=FixedCurrentDocument(
            CurrentEffectiveDocument(
                document_id=DOCUMENT_ID,
                version_id=ORIGINAL_VERSION_ID,
                sections=approved_content_to_sections(original),
            )
        ),
        approved_content_provider=FixedApprovedContent(
            {
                ORIGINAL_VERSION_ID: original,
                AMENDMENT_VERSION_ID: amendment,
            }
        ),
    )
    with pytest.raises(PermissionError, match="amendment_access_denied"):
        _review(denied, connection, amendment)


def test_ambiguous_stored_section_mapping_is_rejected(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    review = _review(service, connection, amendment)
    changes = review.to_governance_changes()
    changes[0]["section"] = "1 Annual leave"
    repository.replace_changes(connection, AMENDMENT_VERSION_ID, changes)
    row = repository.list_version_changes(connection, AMENDMENT_VERSION_ID)[0]
    repository.decide_change(
        connection,
        row["change_id"],
        HR_ACCOUNT.email,
        "accepted",
        "Reviewed.",
    )

    with pytest.raises(ValueError, match="do not map uniquely"):
        _resolve(service, connection, amendment)


def test_supplied_metadata_must_match_authoritative_database_record(connection):
    original = _approved_content(ORIGINAL_VERSION_ID, ORIGINAL_SHA256, [("1", "Original")])
    amendment = _approved_content(AMENDMENT_VERSION_ID, AMENDMENT_SHA256, [("1", "Changed")])
    service = _service(original, amendment)
    stale_metadata = _metadata(connection, AMENDMENT_VERSION_ID).model_copy(
        update={"sha256": "f" * 64}
    )

    with pytest.raises(ValueError, match="stale or mismatched"):
        service.build_review(
            connection,
            HR_ACCOUNT,
            original_metadata=_metadata(connection, ORIGINAL_VERSION_ID),
            amendment_metadata=stale_metadata,
            expected_parent_version_id=ORIGINAL_VERSION_ID,
            amendment_content=amendment,
        )
