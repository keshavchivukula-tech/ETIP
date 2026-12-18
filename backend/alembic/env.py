"""Alembic migration environment configuration."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.db.base import Base

# Import all models so Alembic autogenerate detects metadata
from app.modules.analysis.models import (  # noqa: F401
    BidAssessment,
    BidScoreItem,
    TenderBrief,
    TenderRequirement,
    TenderRisk,
)
from app.modules.approval.models import ApprovalRequest, ReviewComment  # noqa: F401
from app.modules.audit.models import AIUsageLog, AuditLog  # noqa: F401
from app.modules.commercial.models import (  # noqa: F401
    CommercialLineItem,
    CommercialSnapshot,
    RateCard,
    RateCardItem,
    WBSEffortItem,
)
from app.modules.config.models import AIProvider, AITaskRoute, SystemConfig  # noqa: F401
from app.modules.iam.models import Role, User, UserRole  # noqa: F401
from app.modules.knowledge.models import KnowledgeFile, KnowledgeItem, ResourceProfile  # noqa: F401
from app.modules.matching.models import CapabilityMatch  # noqa: F401
from app.modules.proposal.models import (  # noqa: F401
    ComplianceItem,
    ProposalSection,
    ProposalVersion,
)
from app.modules.submission.models import SubmissionPackage  # noqa: F401
from app.modules.tenders.models import DocumentBlock, Tender, TenderDocument  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL_SYNC)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
