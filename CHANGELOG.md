# Changelog

All notable changes to this project are documented in this file.

## [1.0.0] - 2026-08-08
### Added
- Initial release: unified AI customer support across website chat,
  WhatsApp, email (Gmail), and Facebook Messenger.
- RAG knowledge base (ChromaDB + sentence-transformers) with
  distance-thresholded retrieval.
- Claude tool-calling AI agent with `search_knowledge_base`,
  `create_support_ticket`, and `escalate_to_human` tools.
- Internal PostgreSQL CRM with optional HubSpot/GoHighLevel mirroring.
- Slack-based human escalation with persisted escalation audit trail.
- Webhook signature verification for WhatsApp and Messenger.
- Idempotent message processing via unique `provider_message_id` constraint.
- Docker/docker-compose deployment, GitHub Actions CI (lint + test + build).
- Example n8n workflows for Slack SLA reminders and CRM reconciliation.
