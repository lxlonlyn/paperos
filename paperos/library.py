"""Backward-compatible imports for the search -> storage workflow.

New code should import from `paperos.workflows.search_storage`.
"""

from .workflows.search_storage import (
    SearchStorageImportResult,
    SearchStorageImportSummary,
    SearchStorageImportWorkflow,
    paper_candidate_to_record,
)

PaperLibraryFacade = SearchStorageImportWorkflow

__all__ = [
    "PaperLibraryFacade",
    "SearchStorageImportResult",
    "SearchStorageImportSummary",
    "SearchStorageImportWorkflow",
    "paper_candidate_to_record",
]
