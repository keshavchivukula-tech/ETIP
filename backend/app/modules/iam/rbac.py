"""Role definitions and fine-grained permission matrix for ETIP RBAC."""

from collections.abc import Iterable
from enum import Enum


class RoleCode(str, Enum):
    ADMIN = "ADMIN"
    TENDER_MANAGER = "TENDER_MANAGER"
    TECH_REVIEWER = "TECH_REVIEWER"
    DELIVERY_PM = "DELIVERY_PM"
    COMMERCIAL_REVIEWER = "COMMERCIAL_REVIEWER"
    MGMT_APPROVER = "MGMT_APPROVER"


class Permission(str, Enum):
    # IAM & Admin Config
    USERS_MANAGE = "users:manage"
    AI_CONFIG_MANAGE = "ai_config:manage"
    SCORING_CONFIG_READ = "scoring_config:read"
    SCORING_CONFIG_WRITE = "scoring_config:write"
    COMMERCIAL_CONFIG_WRITE = "commercial_config:write"

    # Audit & Telemetry
    AUDIT_READ = "audit:read"
    AI_USAGE_READ = "ai_usage:read"

    # Tenders & Intelligence
    TENDER_READ = "tender:read"
    TENDER_WRITE = "tender:write"
    DOCS_UPLOAD = "docs:upload"
    REQS_VERIFY_TECH = "reqs:verify_tech"
    REQS_VERIFY_DELIVERY = "reqs:verify_delivery"
    REQS_VERIFY_COMM = "reqs:verify_comm"

    # Knowledge Repo
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"

    # Effort & Restricted Commercials
    WBS_EFFORT_WRITE = "wbs_effort:write"
    RATE_CARDS_READ = "rate_cards:read"
    RATE_CARDS_WRITE = "rate_cards:write"
    COMMERCIAL_SUMMARY_READ = "commercial_summary:read"
    COMMERCIAL_DETAIL_READ = "commercial_detail:read"
    COMMERCIAL_CALCULATE = "commercial:calculate"

    # Governance & Submission
    BID_GATE_PROPOSE = "bid_gate:propose"
    BID_GATE_APPROVE = "bid_gate:approve"
    APPROVAL_TECH = "approval:tech"
    APPROVAL_DELIVERY = "approval:delivery"
    APPROVAL_COMMERCIAL = "approval:commercial"
    APPROVAL_MGMT_FINAL = "approval:mgmt_final"
    SUBMISSION_EXPORT = "submission:export"


ROLE_DEFINITIONS: dict[RoleCode, str] = {
    RoleCode.ADMIN: "System & AI configuration, user management, and audit oversight",
    RoleCode.TENDER_MANAGER: (
        "End-to-end tender lifecycle, document intake, compliance, and package export"
    ),
    RoleCode.TECH_REVIEWER: (
        "Technical requirement verification, capability matching, and technical proposal review"
    ),
    RoleCode.DELIVERY_PM: (
        "Delivery risk review, team skills/case studies, and rate-blind WBS effort estimation"
    ),
    RoleCode.COMMERCIAL_REVIEWER: (
        "Rate cards, deterministic commercial pricing, tax/margin review, and commercial sign-off"
    ),
    RoleCode.MGMT_APPROVER: (
        "Bid/No-Bid gate decisions, hard-gate exceptions, final approval, and audit oversight"
    ),
}


ROLE_PERMISSIONS: dict[RoleCode, frozenset[Permission]] = {
    RoleCode.ADMIN: frozenset(
        {
            Permission.USERS_MANAGE,
            Permission.AI_CONFIG_MANAGE,
            Permission.SCORING_CONFIG_READ,
            Permission.SCORING_CONFIG_WRITE,
            Permission.COMMERCIAL_CONFIG_WRITE,
            Permission.AUDIT_READ,
            Permission.AI_USAGE_READ,
            Permission.TENDER_READ,
            Permission.TENDER_WRITE,
            Permission.DOCS_UPLOAD,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.RATE_CARDS_READ,
            Permission.RATE_CARDS_WRITE,
        }
    ),
    RoleCode.TENDER_MANAGER: frozenset(
        {
            Permission.SCORING_CONFIG_READ,
            Permission.TENDER_READ,
            Permission.TENDER_WRITE,
            Permission.DOCS_UPLOAD,
            Permission.REQS_VERIFY_TECH,
            Permission.REQS_VERIFY_DELIVERY,
            Permission.REQS_VERIFY_COMM,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.COMMERCIAL_SUMMARY_READ,
            Permission.BID_GATE_PROPOSE,
            Permission.SUBMISSION_EXPORT,
        }
    ),
    RoleCode.TECH_REVIEWER: frozenset(
        {
            Permission.TENDER_READ,
            Permission.REQS_VERIFY_TECH,
            Permission.KNOWLEDGE_READ,
            Permission.APPROVAL_TECH,
        }
    ),
    RoleCode.DELIVERY_PM: frozenset(
        {
            Permission.TENDER_READ,
            Permission.REQS_VERIFY_DELIVERY,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.WBS_EFFORT_WRITE,
            Permission.APPROVAL_DELIVERY,
        }
    ),
    RoleCode.COMMERCIAL_REVIEWER: frozenset(
        {
            Permission.TENDER_READ,
            Permission.REQS_VERIFY_COMM,
            Permission.KNOWLEDGE_READ,
            Permission.COMMERCIAL_CONFIG_WRITE,
            Permission.RATE_CARDS_READ,
            Permission.RATE_CARDS_WRITE,
            Permission.COMMERCIAL_SUMMARY_READ,
            Permission.COMMERCIAL_DETAIL_READ,
            Permission.COMMERCIAL_CALCULATE,
            Permission.APPROVAL_COMMERCIAL,
        }
    ),
    RoleCode.MGMT_APPROVER: frozenset(
        {
            Permission.SCORING_CONFIG_READ,
            Permission.AUDIT_READ,
            Permission.AI_USAGE_READ,
            Permission.TENDER_READ,
            Permission.KNOWLEDGE_READ,
            Permission.RATE_CARDS_READ,
            Permission.COMMERCIAL_SUMMARY_READ,
            Permission.COMMERCIAL_DETAIL_READ,
            Permission.BID_GATE_APPROVE,
            Permission.APPROVAL_MGMT_FINAL,
        }
    ),
}


def resolve_permissions(roles: Iterable[str]) -> set[Permission]:
    """Compute the union of permissions granted to a user's assigned role codes."""
    granted: set[Permission] = set()
    for role_str in roles:
        try:
            role_enum = RoleCode(role_str)
        except ValueError:
            continue
        granted.update(ROLE_PERMISSIONS.get(role_enum, frozenset()))
    return granted


def has_any_role(user_roles: Iterable[str], allowed_roles: Iterable[RoleCode]) -> bool:
    """Return True if user holds at least one allowed role."""
    user_set = set(user_roles)
    return any(role.value in user_set for role in allowed_roles)


def has_permission(user_roles: Iterable[str], permission: Permission) -> bool:
    """Return True if user's roles grant the requested permission."""
    return permission in resolve_permissions(user_roles)
