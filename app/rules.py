from .schemas import FinalOutput

def apply_confidence_guard(output: FinalOutput, search_count: int, page_count: int) -> FinalOutput:
    for finding in output.findings:
        if finding.sourceType == "search" and finding.confidence == "high":
            finding.confidence = "medium"
        if finding.confidence == "high" and (
            not finding.evidenceIds
            or finding.sourceType not in ("profile", "document", "image", "website")
        ):
            finding.confidence = "medium"
    if search_count > 0 and page_count == 0 and output.confidence == "high":
        output.confidence = "medium"
    return output
