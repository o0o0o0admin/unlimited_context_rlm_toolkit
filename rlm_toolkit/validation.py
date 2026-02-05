"""RLM Result Validation System

Detects garbage, low confidence, and hallucinations.
Prevents bad decisions based on poor analysis.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set


@dataclass
class ValidationResult:
    """Validation result for chunk analysis."""

    is_valid: bool
    confidence: float  # 0.0 to 1.0
    warnings: List[str]
    quality_score: int  # 0 to 100
    issues: List[Dict[str, Any]]
    recommendation: str
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationRule:
    """A validation rule with pattern and severity."""

    name: str
    pattern: str
    severity: str  # 'critical', 'high', 'medium', 'low'
    message: str
    score_penalty: int


class ResultValidator:
    """
    Validates RLM subagent outputs.
    Detects common failure modes:
    - Hallucinations (made-up content)
    - Generic responses (vague, non-specific)
    - Partial failures (truncated/corrupted)
    - Low confidence (uncertain findings)
    """

    def __init__(self):
        self.rules: List[ValidationRule] = []
        self._setup_default_rules()

    def _setup_default_rules(self):
        """Setup default validation rules."""
        # Critical issues
        self.rules.extend(
            [
                ValidationRule(
                    name="not_dict",
                    pattern=r"^\s*\[.*\]\s*$",  # Array instead of dict
                    severity="critical",
                    message="Result is not a dictionary/object",
                    score_penalty=100,
                ),
            ]
        )

        # High severity - hallucination patterns
        self.rules.extend(
            [
                ValidationRule(
                    name="uncertainty",
                    pattern=r"(?i)(i think|probably|maybe|perhaps|possibly|might|could be)",
                    severity="high",
                    message="Uncertainty language detected",
                    score_penalty=20,
                ),
                ValidationRule(
                    name="claims_nonexistence",
                    pattern=r"(?i)(i don\'t see|not visible|cannot find|doesn\'t exist|not present)",
                    severity="high",
                    message="Claims non-existence without proof",
                    score_penalty=25,
                ),
                ValidationRule(
                    name="unverified_reference",
                    pattern=r"(?i)(appears to be|seems like|looks like)\s*\.{3,}",
                    severity="high",
                    message="Vague reference with ellipsis",
                    score_penalty=15,
                ),
            ]
        )

        # Medium severity - generic patterns
        self.rules.extend(
            [
                ValidationRule(
                    name="generic_opening",
                    pattern=r"(?i)^(this is a|the file contains|as you can see|here is)",
                    severity="medium",
                    message="Generic opening statement",
                    score_penalty=10,
                ),
                ValidationRule(
                    name="vague_counts",
                    pattern=r"(?i)(various|several|many|some|a few|a number of) (things|items|elements|parts)",
                    severity="medium",
                    message="Non-specific counts",
                    score_penalty=10,
                ),
                ValidationRule(
                    name="generic_quality",
                    pattern=r"(?i)(code|content|text) is (well|nicely|properly|appropriately)",
                    severity="medium",
                    message="Vague quality assessment",
                    score_penalty=10,
                ),
            ]
        )

        # Low severity - style issues
        self.rules.extend(
            [
                ValidationRule(
                    name="generic_closing",
                    pattern=r"(?i)(in general|in summary|in conclusion|overall)",
                    severity="low",
                    message="Generic closing",
                    score_penalty=5,
                ),
            ]
        )

    def validate(
        self,
        result: Dict[str, Any],
        chunk_content: Optional[str] = None,
        query: Optional[str] = None,
    ) -> ValidationResult:
        """
        Validate a chunk analysis result.

        Args:
            result: The subagent output (dict)
            chunk_content: Original chunk content for cross-check
            query: The query/question asked

        Returns:
            ValidationResult with confidence and warnings
        """
        issues: List[Dict[str, Any]] = []
        warnings: List[str] = []
        score = 100

        # Check 1: Is it valid JSON/dict?
        if not isinstance(result, dict):
            return ValidationResult(
                is_valid=False,
                confidence=0.0,
                warnings=["Result is not a valid dictionary"],
                quality_score=0,
                issues=[{"type": "format_error", "severity": "critical"}],
                recommendation="REJECT - Invalid format",
                details={"result_type": type(result).__name__},
            )

        # Check 2: Required fields present?
        required_fields = ["findings", "analysis", "summary"]
        has_required = any(field in result for field in required_fields)

        if not has_required:
            issues.append(
                {
                    "type": "missing_fields",
                    "severity": "high",
                    "message": f"Missing standard fields: {required_fields}",
                }
            )
            warnings.append("Result missing standard fields")
            score -= 20

        # Check 3: Apply all validation rules
        result_text = str(result).lower()
        for rule in self.rules:
            if re.search(rule.pattern, result_text):
                issues.append(
                    {
                        "type": rule.name,
                        "severity": rule.severity,
                        "message": rule.message,
                        "pattern": rule.pattern,
                    }
                )
                warnings.append(f"{rule.severity.upper()}: {rule.message}")
                score -= rule.score_penalty

        # Check 4: Cross-check with chunk content
        if chunk_content and "findings" in result:
            findings = result["findings"]
            if isinstance(findings, list):
                unverified = self._verify_findings(findings, chunk_content)
                if unverified:
                    for finding in unverified[:3]:  # Limit to first 3
                        issues.append(
                            {
                                "type": "unverified_reference",
                                "severity": "high",
                                "finding": finding[:50],
                            }
                        )
                        warnings.append(f"Finding not verified: {finding[:50]}...")
                        score -= 25

        # Check 5: Confidence indicators
        stated_confidence = result.get("confidence", result.get("certainty"))
        if stated_confidence is not None:
            try:
                conf_val = float(stated_confidence)
                if conf_val < 0.5:
                    warnings.append(f"Low stated confidence: {conf_val:.0%}")
                    score -= 20
            except (ValueError, TypeError):
                pass

        # Check 6: Content coverage
        if chunk_content:
            coverage = self._estimate_coverage(result, chunk_content)
            if coverage < 0.3:
                warnings.append(f"Low content coverage: {coverage:.0%}")
                score -= 15

        # Calculate final confidence
        confidence = max(0.0, min(1.0, score / 100))
        is_valid = score >= 50 and confidence >= 0.3

        # Generate recommendation
        if score >= 80:
            recommendation = "ACCEPT - High quality"
        elif score >= 60:
            recommendation = (
                "ACCEPT_WITH_REVIEW - Moderate quality, spot-check findings"
            )
        elif score >= 40:
            recommendation = "REVIEW_REQUIRED - Multiple issues detected"
        else:
            recommendation = "REJECT - Poor quality, re-analyze chunk"

        return ValidationResult(
            is_valid=is_valid,
            confidence=confidence,
            warnings=warnings,
            quality_score=max(0, score),
            issues=issues,
            recommendation=recommendation,
            details={
                "has_findings": "findings" in result,
                "finding_count": len(result.get("findings", [])),
                "stated_confidence": stated_confidence,
            },
        )

    def _verify_findings(
        self,
        findings: List[Dict[str, Any]],
        chunk_content: str,
    ) -> List[str]:
        """Verify that findings reference actual content."""
        unverified: List[str] = []
        chunk_lower = chunk_content.lower()

        for finding in findings:
            if isinstance(finding, dict):
                # Check various possible fields
                texts_to_check = []
                for key in ["text", "match", "quote", "content", "reference"]:
                    if key in finding and finding[key]:
                        texts_to_check.append(str(finding[key]))

                # Also check 'value' if it's a string
                if "value" in finding and isinstance(finding["value"], str):
                    texts_to_check.append(finding["value"])

                verified = False
                for text in texts_to_check:
                    if len(text) > 5:
                        # Try exact match
                        if text.lower() in chunk_lower:
                            verified = True
                            break
                        # Try fuzzy match (80% similarity)
                        if self._fuzzy_match(text, chunk_content, threshold=0.8):
                            verified = True
                            break

                if not verified and texts_to_check:
                    unverified.append(texts_to_check[0])

        return unverified

    def _fuzzy_match(
        self,
        text: str,
        content: str,
        threshold: float = 0.8,
    ) -> bool:
        """Check if text approximately matches content."""
        text = text.lower().strip()
        content = content.lower()

        # Extract words
        text_words = set(text.split())
        if not text_words:
            return False

        # Check for word overlap in sliding windows
        content_words = content.split()
        window_size = len(text_words)

        for i in range(len(content_words) - window_size + 1):
            window = set(content_words[i : i + window_size])
            overlap = len(text_words & window) / len(text_words)
            if overlap >= threshold:
                return True

        return False

    def _estimate_coverage(
        self,
        result: Dict[str, Any],
        chunk_content: str,
    ) -> float:
        """Estimate how much of the chunk was actually analyzed."""
        # Simple heuristic: if findings reference specific parts, coverage is good
        findings = result.get("findings", [])
        if not findings:
            return 0.0

        if isinstance(findings, list):
            # Count unique references
            references: Set[str] = set()
            for finding in findings:
                if isinstance(finding, dict):
                    for key in ["line", "span", "position", "index"]:
                        if key in finding:
                            references.add(str(finding[key]))

            # More unique references = better coverage
            if len(references) > 10:
                return 0.8
            elif len(references) > 5:
                return 0.6
            elif len(references) > 0:
                return 0.4
            else:
                return 0.2

        return 0.5  # Default

    def add_rule(self, rule: ValidationRule):
        """Add a custom validation rule."""
        self.rules.append(rule)

    def validate_batch(
        self,
        results: List[Dict[str, Any]],
        chunks: Optional[List[str]] = None,
        query: Optional[str] = None,
    ) -> List[ValidationResult]:
        """Validate multiple results in batch."""
        validations: List[ValidationResult] = []

        for i, result in enumerate(results):
            chunk = chunks[i] if chunks and i < len(chunks) else None
            validation = self.validate(result, chunk, query)
            validations.append(validation)

        return validations

    def get_quality_summary(
        self,
        validations: List[ValidationResult],
    ) -> Dict[str, Any]:
        """Get summary statistics for a batch of validations."""
        if not validations:
            return {
                "total": 0,
                "valid": 0,
                "invalid": 0,
                "avg_confidence": 0.0,
                "avg_quality": 0,
            }

        valid_count = sum(1 for v in validations if v.is_valid)
        avg_confidence = sum(v.confidence for v in validations) / len(validations)
        avg_quality = sum(v.quality_score for v in validations) / len(validations)

        # Count issues by severity
        severity_counts: Dict[str, int] = {}
        for v in validations:
            for issue in v.issues:
                sev = issue.get("severity", "unknown")
                severity_counts[sev] = severity_counts.get(sev, 0) + 1

        return {
            "total": len(validations),
            "valid": valid_count,
            "invalid": len(validations) - valid_count,
            "validity_rate": valid_count / len(validations),
            "avg_confidence": avg_confidence,
            "avg_quality": avg_quality,
            "issues_by_severity": severity_counts,
        }


# Convenience function
def validate(
    result: Dict[str, Any],
    chunk_content: Optional[str] = None,
    query: Optional[str] = None,
) -> ValidationResult:
    """Convenience function for one-off validation.

    Args:
        result: The result to validate
        chunk_content: Original content for verification
        query: The query that produced the result

    Returns:
        ValidationResult with quality assessment

    Example:
        >>> validator = ResultValidator()
        >>> result = {"findings": [{"text": "found issue"}]}
        >>> v = validate(result, "original content here", "find bugs")
        >>> print(v.recommendation)
    """
    validator = ResultValidator()
    return validator.validate(result, chunk_content, query)
