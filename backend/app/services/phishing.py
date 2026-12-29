import re
from urllib.parse import urlsplit

from backend.app.schemas.phishing import (
    PhishingAnalysisRequest,
    PhishingAnalysisResponse,
    PhishingContentType,
    PhishingFinding,
)


SENSITIVE_VALUE_PATTERN = re.compile(
    r"(?i)\b(password|passcode|otp|one[- ]time code)\b(\s*[:=]\s*)\S+"
)
URL_PATTERN = re.compile(r"https?://[^\s<>()\"']+", re.IGNORECASE)
URGENCY_TERMS = ("urgent", "immediately", "suspended", "verify now", "act now", "expires today")
SECRET_TERMS = ("password", "passcode", "one-time code", "verification code", "otp")


def redact_sensitive_values(content: str) -> str:
    return SENSITIVE_VALUE_PATTERN.sub(r"\1\2[REDACTED]", content)


def analyze_content(request: PhishingAnalysisRequest) -> PhishingAnalysisResponse:
    findings: list[PhishingFinding] = []
    content = request.content.strip()

    if request.content_type == PhishingContentType.URL:
        candidate = content
        explicit_scheme = re.match(r"^([a-z][a-z\d+.-]*):", candidate, re.IGNORECASE)
        unsupported_scheme = explicit_scheme and explicit_scheme.group(1).lower() not in {"http", "https"}
        if unsupported_scheme:
            findings.append(
                PhishingFinding(
                    code="URL_UNSUPPORTED_SCHEME",
                    title="Unsupported link scheme",
                    explanation="This is not a standard web address. Do not open it; use a trusted channel to verify the sender.",
                )
            )
        else:
            if not re.match(r"^https?://", candidate, re.IGNORECASE):
                candidate = f"https://{candidate}"
            try:
                parsed = urlsplit(candidate)
                hostname = parsed.hostname
                if not hostname:
                    findings.append(
                        PhishingFinding(
                            code="URL_NO_HOST",
                            title="No recognizable hostname",
                            explanation="The submitted text does not contain a hostname that this local parser can inspect.",
                        )
                    )
                else:
                    if parsed.username is not None or parsed.password is not None:
                        findings.append(
                            PhishingFinding(
                                code="URL_EMBEDDED_CREDENTIALS",
                                title="Credentials appear inside the URL",
                                explanation="URLs containing text before the hostname can disguise the destination. Do not open it.",
                            )
                        )
                    if hostname.startswith("xn--") or ".xn--" in hostname:
                        findings.append(
                            PhishingFinding(
                                code="URL_IDN_HOST",
                                title="Internationalized hostname",
                                explanation="This hostname uses encoded international characters; inspect the spelling carefully.",
                            )
                        )
                    if parsed.scheme.lower() != "https":
                        findings.append(
                            PhishingFinding(
                                code="URL_NOT_HTTPS",
                                title="Connection is not HTTPS",
                                explanation="The URL does not specify HTTPS. This alone does not determine whether a site is malicious.",
                            )
                        )
                    if len(hostname.split(".")) > 4:
                        findings.append(
                            PhishingFinding(
                                code="URL_MANY_SUBDOMAINS",
                                title="Many hostname labels",
                                explanation="The hostname has several subdomain labels. Check the registered domain rather than the visible brand words.",
                            )
                        )
            except ValueError:
                findings.append(
                    PhishingFinding(
                        code="URL_PARSE_ERROR",
                        title="URL could not be parsed",
                        explanation="The submitted text is not in a URL form this local parser recognizes.",
                    )
                )
    else:
        lower_content = content.casefold()
        if any(term in lower_content for term in URGENCY_TERMS):
            findings.append(
                PhishingFinding(
                    code="MESSAGE_URGENCY",
                    title="Urgency language",
                    explanation="Urgent language can be used to pressure people into acting before checking a request.",
                )
            )
        if any(term in lower_content for term in SECRET_TERMS):
            findings.append(
                PhishingFinding(
                    code="MESSAGE_SECRET_REQUEST",
                    title="Message mentions authentication secrets",
                    explanation="Never share passwords, one-time codes, or recovery codes in response to a message.",
                )
            )
        if URL_PATTERN.search(content):
            findings.append(
                PhishingFinding(
                    code="MESSAGE_CONTAINS_LINK",
                    title="Message contains a link",
                    explanation="Do not open a suspicious link. Check its address through a trusted channel instead.",
                )
            )

    return PhishingAnalysisResponse(
        contentType=request.content_type,
        findings=findings,
        assessment="REVIEW_RECOMMENDED" if findings else "NO_OBVIOUS_INDICATORS",
        source="Local rule-based inspection",
        externalLookup=False,
        humanReviewRequired=True,
    )
