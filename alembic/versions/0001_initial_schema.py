"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-08

"""
import sqlalchemy as sa

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

channel_enum = sa.Enum("website", "whatsapp", "email", "messenger", name="channel")
direction_enum = sa.Enum("inbound", "outbound", name="messagedirection")
sender_enum = sa.Enum("customer", "ai_agent", "human_agent", name="messagesender")
status_enum = sa.Enum("open", "pending", "escalated", "resolved", "closed", name="ticketstatus")


def upgrade() -> None:
    bind = op.get_bind()
    channel_enum.create(bind, checkfirst=True)
    direction_enum.create(bind, checkfirst=True)
    sender_enum.create(bind, checkfirst=True)
    status_enum.create(bind, checkfirst=True)

    op.create_table(
        "contacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("channel", channel_enum, nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("channel", "external_id", name="uq_contact_channel_external_id"),
    )

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("contact_id", sa.String(36), sa.ForeignKey("contacts.id"), nullable=False),
        sa.Column("channel", channel_enum, nullable=False),
        sa.Column("is_escalated", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_conversation_contact_channel", "conversations", ["contact_id", "channel"])

    op.create_table(
        "messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("direction", direction_enum, nullable=False),
        sa.Column("sender", sender_enum, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("provider_message_id", sa.String(255), nullable=True, unique=True),
        sa.Column("tool_calls", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_message_conversation_created", "messages", ["conversation_id", "created_at"])

    op.create_table(
        "tickets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("contact_id", sa.String(36), sa.ForeignKey("contacts.id"), nullable=False),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("status", status_enum, nullable=False, server_default="open"),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("external_crm_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "escalation_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("slack_message_ts", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("escalation_events")
    op.drop_table("tickets")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("contacts")
    status_enum.drop(op.get_bind(), checkfirst=True)
    sender_enum.drop(op.get_bind(), checkfirst=True)
    direction_enum.drop(op.get_bind(), checkfirst=True)
    channel_enum.drop(op.get_bind(), checkfirst=True)
