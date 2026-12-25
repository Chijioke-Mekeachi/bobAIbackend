from .schemas import FinalOutput

def apply_confidence_guard(output: FinalOutput, search_count: int, page_count: int) -> FinalOutput:
    if search_count > 0 and page_count == 0 and output.confidence == "high":
        output.confidence = "medium"
    return output
