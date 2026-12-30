from app.documents.registry import resolve
from app.graph.state import ScanState


def validation_node(state: ScanState) -> ScanState:
    handler = resolve(state["input"].document_type)
    result = handler.validate(state["document"])
    return {
        "validation": result.details,
        "flags": result.flags,
        "errors": result.errors,
        "node_trace": ["validation_node"],
    }
