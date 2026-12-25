from app.schemas import FinalOutput

def test_final_output_limits_followups():
 import pytest
 with pytest.raises(Exception): FinalOutput(message="x",followUpQuestions=["a","b","c"])

def test_confidence_schema():
 assert FinalOutput(message="x",confidence="medium").confidence=="medium"

def test_search_snippet_only_confidence_capped():
 from app.rules import apply_confidence_guard
 output=FinalOutput(message="Claim",confidence="high")
 assert apply_confidence_guard(output,search_count=1,page_count=0).confidence=="medium"

def test_non_search_evidence_does_not_auto_downgrade():
 from app.rules import apply_confidence_guard
 output=FinalOutput(message="Claim",confidence="high")
 assert apply_confidence_guard(output,search_count=1,page_count=1).confidence=="high"

def test_finding_requires_structured_fields_and_search_cannot_be_high():
 import pytest
 from app.schemas import Finding, FinalOutput
 with pytest.raises(Exception):
  Finding(title="Missing fields")
 finding=Finding(
  id="finding-1",
  title="Market signal",
  category="Marketing",
  sourceType="search",
  observation="Observed in search",
  confidence="high",
  limitations="Not fetched",
  recommendation="Verify directly",
 )
 output=FinalOutput(message="Claim",findings=[finding])
 from app.rules import apply_confidence_guard
 apply_confidence_guard(output,search_count=1,page_count=0)
 assert finding.confidence=="medium"
