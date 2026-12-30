from app.documents.base import DocumentHandler
from app.documents.passport.handler import PassportChecks, PassportHandler
from app.documents.passport.schema import DocumentExtraction

type Handler = DocumentHandler[DocumentExtraction, PassportChecks]

_HANDLERS: dict[str, Handler] = {PassportHandler.document_type: PassportHandler()}


def resolve(document_type: str | None) -> Handler:
    key = PassportHandler.document_type if document_type is None else document_type.strip().lower()
    if key not in _HANDLERS:
        raise ValueError("Unsupported document type.")
    return _HANDLERS[key]
