"""Fail-closed bridge between governed amendments and typed resolution."""

import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.database import documents as repository
from app.document_extraction.models import ApprovedContent
from app.knowledge_base.extraction_adapter import approved_content_to_sections
from app.knowledge_base.version_resolution import apply_amendment_with_provenance
from app.schemas.auth import RegisteredUser
from app.schemas.document_versions import EffectiveSection, SourceReference


class GovernedVersionMetadata(BaseModel):
    """Authoritative fields needed to identify an immutable governed version."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    document_id: str
    version_id: str
    parent_version_id: str | None
    version_number: str
    upload_kind: Literal["original", "amendment"]
    status: Literal["effective", "proposed", "superseded", "rejected"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effective_date: str | None = None


class CurrentEffectiveDocument(BaseModel):
    """Current resolved sections and their original extraction provenance."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    version_id: str
    sections: list[EffectiveSection]


class AmendmentChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_id: str
    change_type: Literal["added", "modified", "unchanged", "deleted"]
    original_text: str | None = None
    proposed_text: str | None = None
    original_source_references: list[SourceReference] = Field(default_factory=list)
    proposed_source_references: list[SourceReference] = Field(default_factory=list)
    required: bool


class AmendmentReview(BaseModel):
    """Typed comparison suitable for persisting in governed-document changes."""

    model_config = ConfigDict(extra="forbid")

    document_id: str
    expected_parent_version_id: str
    amendment_version_id: str
    changes: list[AmendmentChange]

    def to_governance_changes(self) -> list[dict[str, object]]:
        change_types = {"deleted": "removed"}
        return [
            {
                "section": change.section_id,
                "type": change_types.get(change.change_type, change.change_type),
                "old_content": change.original_text,
                "proposed_content": change.proposed_text,
                "summary": (
                    f"{change.change_type.capitalize()} section "
                    f"{change.section_id}."
                ),
                "required": change.required,
            }
            for change in self.changes
        ]


class AmendmentResolution(BaseModel):
    """Resolved sections ready for a separately authorized publisher."""

    model_config = ConfigDict(extra="forbid")

    review: AmendmentReview
    effective_sections: list[EffectiveSection]
    approved_sections: list[str]
    rejected_sections: list[str]


class AmendmentAccessPolicy(Protocol):
    """Member 3 authorization hook; it must check current record scope."""

    def is_authorized(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        document_id: str,
        parent_version_id: str,
        amendment_version_id: str,
    ) -> bool: ...


class CurrentEffectiveDocumentProvider(Protocol):
    """Member 3 hook for loading the active resolved state, not raw extraction."""

    def get_current_effective_document(
        self,
        connection: sqlite3.Connection,
        document_id: str,
        version_id: str,
    ) -> CurrentEffectiveDocument | None: ...


class ApprovedContentProvider(Protocol):
    """Provides only extraction results finalized by the extraction review service."""

    def get_approved_content(
        self,
        connection: sqlite3.Connection,
        version_id: str,
    ) -> ApprovedContent | None: ...


class AmendmentActivationPolicy(Protocol):
    """Member 3 hook authorizing activation preparation; it never activates."""

    def may_prepare_activation(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        document_id: str,
        parent_version_id: str,
        amendment_version_id: str,
        approved_sections: Sequence[str],
        deleted_sections: Sequence[str],
    ) -> bool: ...


class VersionAuthority(Protocol):
    """Loads immutable version metadata and the authoritative active pointer."""

    def get_version(
        self, connection: sqlite3.Connection, version_id: str
    ) -> Mapping[str, object] | None: ...

    def current_version_id(
        self, connection: sqlite3.Connection, document_id: str
    ) -> str | None: ...


class GovernedVersionAuthority:
    """Default authority for the original governed-document tables."""

    def get_version(
        self, connection: sqlite3.Connection, version_id: str
    ) -> Mapping[str, object] | None:
        return repository.get_version(connection, version_id)

    def current_version_id(
        self, connection: sqlite3.Connection, document_id: str
    ) -> str | None:
        return repository.current_version_id(connection, document_id)


class DenyAmendmentAccess:
    def is_authorized(
        self,
        _connection: sqlite3.Connection,
        _account: RegisteredUser,
        _document_id: str,
        _parent_version_id: str,
        _amendment_version_id: str,
    ) -> bool:
        return False


class NoCurrentEffectiveDocument:
    def get_current_effective_document(
        self,
        _connection: sqlite3.Connection,
        _document_id: str,
        _version_id: str,
    ) -> None:
        return None


class ExtractionServiceApprovedContentProvider:
    """Adapter to the existing extraction service's finalized-content gate."""

    def get_approved_content(
        self,
        connection: sqlite3.Connection,
        version_id: str,
    ) -> ApprovedContent | None:
        from app.document_extraction.service import ExtractionService

        return ExtractionService(connection).get_approved_content(version_id)


class DenyAmendmentActivation:
    def may_prepare_activation(
        self,
        _connection: sqlite3.Connection,
        _account: RegisteredUser,
        _document_id: str,
        _parent_version_id: str,
        _amendment_version_id: str,
        _approved_sections: Sequence[str],
        _deleted_sections: Sequence[str],
    ) -> bool:
        return False


class AmendmentResolutionService:
    """Compare and resolve proposed amendments without publishing or activating."""

    def __init__(
        self,
        *,
        access_policy: AmendmentAccessPolicy | None = None,
        current_document_provider: CurrentEffectiveDocumentProvider | None = None,
        approved_content_provider: ApprovedContentProvider | None = None,
        activation_policy: AmendmentActivationPolicy | None = None,
        version_authority: VersionAuthority | None = None,
    ) -> None:
        self.access_policy = access_policy or DenyAmendmentAccess()
        self.current_document_provider = (
            current_document_provider or NoCurrentEffectiveDocument()
        )
        self.approved_content_provider = (
            approved_content_provider or ExtractionServiceApprovedContentProvider()
        )
        self.activation_policy = activation_policy or DenyAmendmentActivation()
        self.version_authority = version_authority or GovernedVersionAuthority()

    def build_review(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        *,
        original_metadata: GovernedVersionMetadata | Mapping[str, object],
        amendment_metadata: GovernedVersionMetadata | Mapping[str, object],
        expected_parent_version_id: str,
        amendment_content: ApprovedContent,
        deleted_sections: Iterable[str] = (),
    ) -> AmendmentReview:
        context = self._load_context(
            connection,
            account,
            original_metadata=original_metadata,
            amendment_metadata=amendment_metadata,
            expected_parent_version_id=expected_parent_version_id,
            amendment_content=amendment_content,
            deleted_sections=deleted_sections,
        )
        return context[0]

    def resolve_approved(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        *,
        original_metadata: GovernedVersionMetadata | Mapping[str, object],
        amendment_metadata: GovernedVersionMetadata | Mapping[str, object],
        expected_parent_version_id: str,
        amendment_content: ApprovedContent,
        deleted_sections: Iterable[str] = (),
        decision_overrides: Mapping[str, str] | None = None,
    ) -> AmendmentResolution:
        review, current, proposed, deleted = self._load_context(
            connection,
            account,
            original_metadata=original_metadata,
            amendment_metadata=amendment_metadata,
            expected_parent_version_id=expected_parent_version_id,
            amendment_content=amendment_content,
            deleted_sections=deleted_sections,
        )
        decisions = (
            self._validated_decisions(connection, review)
            if decision_overrides is None
            else self._validate_decision_overrides(review, decision_overrides)
        )
        approved = {
            section_id
            for section_id, decision in decisions.items()
            if decision == "accepted"
        }
        rejected = {
            section_id
            for section_id, decision in decisions.items()
            if decision == "rejected"
        }
        if not self.activation_policy.may_prepare_activation(
            connection,
            account,
            review.document_id,
            review.expected_parent_version_id,
            review.amendment_version_id,
            sorted(approved),
            sorted(deleted),
        ):
            raise PermissionError("effective_activation_not_authorized")
        sections = apply_amendment_with_provenance(
            current.sections,
            proposed,
            approved_sections=approved,
            deleted_sections=deleted,
        )
        return AmendmentResolution(
            review=review,
            effective_sections=sections,
            approved_sections=sorted(approved),
            rejected_sections=sorted(rejected),
        )

    def _load_context(
        self,
        connection: sqlite3.Connection,
        account: RegisteredUser,
        *,
        original_metadata: GovernedVersionMetadata | Mapping[str, object],
        amendment_metadata: GovernedVersionMetadata | Mapping[str, object],
        expected_parent_version_id: str,
        amendment_content: ApprovedContent,
        deleted_sections: Iterable[str],
    ) -> tuple[
        AmendmentReview,
        CurrentEffectiveDocument,
        list[EffectiveSection],
        set[str],
    ]:
        supplied_original = GovernedVersionMetadata.model_validate(original_metadata)
        supplied_amendment = GovernedVersionMetadata.model_validate(amendment_metadata)

        if not self.access_policy.is_authorized(
            connection,
            account,
            supplied_original.document_id,
            expected_parent_version_id,
            supplied_amendment.version_id,
        ):
            raise PermissionError("amendment_access_denied")

        original = self._authoritative_version(connection, supplied_original)
        amendment = self._authoritative_version(connection, supplied_amendment)
        if original.document_id != amendment.document_id:
            raise ValueError("Amendment and parent document identities differ")
        if original.version_id != expected_parent_version_id:
            raise ValueError("Original version does not match expected parent")
        if original.status != "effective":
            raise ValueError("Original version is not effective")
        if self.version_authority.current_version_id(
            connection, original.document_id
        ) != original.version_id:
            raise ValueError("Amendment parent is stale")
        if (
            amendment.status != "proposed"
            or amendment.upload_kind != "amendment"
            or amendment.parent_version_id != original.version_id
        ):
            raise ValueError("Amendment is not proposed against the expected parent")

        state = self.current_document_provider.get_current_effective_document(
            connection, original.document_id, original.version_id
        )
        if state is None:
            raise ValueError("Current effective document state is unavailable")
        state = CurrentEffectiveDocument.model_validate(state)
        if (state.document_id, state.version_id) != (
            original.document_id,
            original.version_id,
        ):
            raise ValueError("Current effective document state is stale")
        self._validate_current_sources(connection, state)

        provided_content = ApprovedContent.model_validate(amendment_content)
        finalized_content = self.approved_content_provider.get_approved_content(
            connection, amendment.version_id
        )
        if finalized_content is None:
            raise ValueError("Amendment extraction is not finalized and approved")
        finalized_content = ApprovedContent.model_validate(finalized_content)
        if provided_content != finalized_content:
            raise ValueError("Supplied extraction content is not the finalized result")
        if (
            finalized_content.document_id != amendment.document_id
            or finalized_content.version_id != amendment.version_id
            or finalized_content.source_sha256 != amendment.sha256
        ):
            raise ValueError("Approved extraction identity or fingerprint mismatch")

        proposed = approved_content_to_sections(finalized_content)
        for section in proposed:
            for source in section.source_references:
                if (
                    source.source_document_id != amendment.document_id
                    or source.source_version_id != amendment.version_id
                    or source.source_sha256 != amendment.sha256
                ):
                    raise ValueError("Amendment section source identity mismatch")

        deleted_values = list(deleted_sections)
        if (
            isinstance(deleted_sections, (str, bytes))
            or any(
                not isinstance(section_id, str) or not section_id
                for section_id in deleted_values
            )
            or len(deleted_values) != len(set(deleted_values))
        ):
            raise ValueError("Explicit section deletions must be unique section IDs")
        deleted = set(deleted_values)
        current_ids = {section.section_id for section in state.sections}
        proposed_ids = {section.section_id for section in proposed}
        if deleted - current_ids or deleted & proposed_ids:
            raise ValueError("Invalid or ambiguous explicit section deletion")

        review = self._compare(
            state,
            proposed,
            deleted,
            amendment,
        )
        return review, state, proposed, deleted

    def _authoritative_version(
        self,
        connection: sqlite3.Connection,
        supplied: GovernedVersionMetadata,
    ) -> GovernedVersionMetadata:
        row = self.version_authority.get_version(connection, supplied.version_id)
        if row is None:
            raise ValueError("Governed version does not exist")
        authoritative = GovernedVersionMetadata.model_validate(row)
        if authoritative != supplied:
            raise ValueError("Supplied version metadata is stale or mismatched")
        return authoritative

    def _validate_current_sources(
        self,
        connection: sqlite3.Connection,
        state: CurrentEffectiveDocument,
    ) -> None:
        section_ids: set[str] = set()
        for section in state.sections:
            if section.section_id in section_ids:
                raise ValueError(f"Duplicate current section: {section.section_id}")
            section_ids.add(section.section_id)
            for source in section.source_references:
                if source.source_document_id != state.document_id:
                    raise ValueError("Current section cites another governed document")
                row = self.version_authority.get_version(
                    connection, source.source_version_id
                )
                if row is None:
                    raise ValueError("Current section source version does not exist")
                metadata = GovernedVersionMetadata.model_validate(row)
                if (
                    metadata.document_id != source.source_document_id
                    or metadata.sha256 != source.source_sha256
                ):
                    raise ValueError("Current section source fingerprint mismatch")

    @staticmethod
    def _compare(
        current: CurrentEffectiveDocument,
        proposed: Sequence[EffectiveSection],
        deleted: set[str],
        amendment: GovernedVersionMetadata,
    ) -> AmendmentReview:
        current_by_id = {section.section_id: section for section in current.sections}
        proposed_by_id = {section.section_id: section for section in proposed}
        changes: list[AmendmentChange] = []

        for section in current.sections:
            section_id = section.section_id
            if section_id in deleted:
                change_type = "deleted"
                proposal = None
            else:
                proposal = proposed_by_id.get(section_id)
                change_type = (
                    "unchanged"
                    if proposal is None or proposal.text == section.text
                    else "modified"
                )
            changes.append(
                AmendmentChange(
                    section_id=section_id,
                    change_type=change_type,
                    original_text=section.text,
                    proposed_text=proposal.text if proposal else None,
                    original_source_references=section.source_references,
                    proposed_source_references=(
                        proposal.source_references if proposal else []
                    ),
                    required=change_type != "unchanged",
                )
            )

        for section in proposed:
            if section.section_id not in current_by_id:
                changes.append(
                    AmendmentChange(
                        section_id=section.section_id,
                        change_type="added",
                        proposed_text=section.text,
                        proposed_source_references=section.source_references,
                        required=True,
                    )
                )

        return AmendmentReview(
            document_id=current.document_id,
            expected_parent_version_id=current.version_id,
            amendment_version_id=amendment.version_id,
            changes=changes,
        )

    @staticmethod
    def _validated_decisions(
        connection: sqlite3.Connection,
        review: AmendmentReview,
    ) -> dict[str, str]:
        rows = repository.list_version_changes(
            connection, review.amendment_version_id
        )
        expected = {change.section_id: change for change in review.changes}
        seen: set[str] = set()
        decisions: dict[str, str] = {}
        expected_types = {
            "added": "added",
            "modified": "modified",
            "unchanged": "unchanged",
            "deleted": "removed",
        }

        for row in rows:
            section_id = row["section_key"]
            change = expected.get(section_id)
            if change is None or section_id in seen:
                raise ValueError("Stored governance changes do not map uniquely")
            seen.add(section_id)
            if (
                row["change_type"] != expected_types[change.change_type]
                or row["old_content"] != change.original_text
                or row["proposed_content"] != change.proposed_text
                or bool(row["required"]) != change.required
            ):
                raise ValueError("Stored governance comparison is stale")
            decision = row["decision"]
            if decision is not None and (
                not row["reviewer"] or not row["decided_at"]
            ):
                raise ValueError("Stored change decision is missing its review record")
            if change.required:
                if decision not in {"accepted", "rejected"}:
                    raise ValueError("Every proposed change must be explicitly reviewed")
                decisions[section_id] = decision

        if seen != set(expected):
            raise ValueError("Stored governance comparison is incomplete")
        return decisions

    @staticmethod
    def _validate_decision_overrides(
        review: AmendmentReview,
        decision_overrides: Mapping[str, str],
    ) -> dict[str, str]:
        required_ids = {
            change.section_id for change in review.changes if change.required
        }
        if set(decision_overrides) != required_ids:
            raise ValueError("Every proposed change must be explicitly reviewed")
        if any(
            decision not in {"accepted", "rejected"}
            for decision in decision_overrides.values()
        ):
            raise ValueError("Invalid section review decision")
        return dict(decision_overrides)
